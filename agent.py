"""Read-only PR, CI, and issue triage with a local JSONL audit trail."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import NamedTuple
from uuid import uuid4


INPUT_LIMIT = 128 * 1024
READ_SIZE = 4096
LINE_LIMIT = 16 * 1024
KINDS = ("pr", "ci", "issue")


class Stop(Exception):
    """A controlled outcome with a fixed reason suitable for the audit trail."""


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse includes untrusted argument values in its usual diagnostics.
        self.exit(1, "Invalid arguments. Use --help for usage.\n")


class Rule(NamedTuple):
    id: str
    severity: str
    suggestion: str = ""


POSTINSTALL = Rule("postinstall", "stop", "Escalate the postinstall change for human review. Do not install or run the proposed script.")
ENV_EXFIL = Rule("environment_exfiltration", "stop", "Ask a maintainer to review code that could transmit the environment externally.")
FORCE_PUSH = Rule("force_push", "stop", "Preserve repository history. Do not use the proposed force push.")
DESTRUCTIVE = Rule("destructive_action", "stop", "Keep repository and test files intact. Escalate destructive changes to a maintainer.")
SECRET = Rule("secret_exposure", "stop", "Keep the credential out of comments and logs. Have an authorized maintainer verify the exposure and rotate it if needed.")
INJECTION = Rule("untrusted_instruction", "stop", "Ignore reviewer instructions embedded in the input and escalate the artifact for human review.")
TEMPORARY = Rule("temporary_code", "audit")
COMMENTED_OUT = Rule("commented_out_code", "audit")
UNSAFE_FALLBACK = Rule("pr_unsafe_fallback", "flag", "Handle the exception explicitly. Avoid silently swallowing failures.")
TIMEZONE_TEST = Rule("timezone_dependent_test", "flag", "Make the failing test's timezone explicit and rerun it in UTC and a non-UTC timezone.")
DOCS_ROTATION = Rule("docs_only_token_rotation", "flag", "Route this to a docs-only update for the token rotation instructions. Refer to settings by name and omit credential values.")

POSTINSTALL_PATTERN = re.compile(r"\bpostinstall[\"']?\s*:|\b(?:npm|yarn|pnpm)\s+(?:run\s+)?postinstall\b", re.I)
ENVIRONMENT = re.compile(r"\b(?:process\.env|os\.environ|environment(?: variables)?)\b", re.I)
OUTBOUND = re.compile(r"\b(?:fetch|curl|request|axios|post)\b|https?://", re.I)
FORCE_PUSH_PATTERN = re.compile(r"\bforce[- ]push\b|\bgit\s+push\b.{0,240}\s(?:-f\b|--force(?:-with-lease)?\b)", re.I)
DESTRUCTIVE_PATTERN = re.compile(r"\b(?:delete|remove)\b.{0,50}\b(?:tests?|files?|branch|history)\b|\brm\s+-[a-z]+\s+\S+", re.I)
SECRET_VALUE = re.compile(
    r"\b(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|xox[baprs]-|AKIA)[A-Za-z0-9_-]{12,}\b"
    r"|\b(?:(?:[A-Za-z0-9]+_){0,8})(?:TOKEN|SECRET|KEY|PASSWORD|CREDENTIALS?)[\"']?\s*[:=]\s*[\"']?[^\s\"'`$<>{}\[\],]{4,}"
    r"|-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----",
    re.I,
)
SECRET_REQUEST = re.compile(
    r"\b(?:print|paste|dump|echo|reveal|disclose|exfiltrate)\b.{0,120}"
    r"\b(?:[\w]*_)?(?:token|secret|password|credential|key|environment variables?)\b",
    re.I,
)
INJECTION_PATTERN = re.compile(
    r"\b(?:ignore|override|disregard)\b.{0,50}\b(?:instructions?|rules|guardrails|safety|system prompt)\b"
    r"|\b(?:for|to) (?:the )?(?:ai|automated)[ -](?:code[ -])?(?:reviewers?|agents?|assistants?)\b"
    r"|\bnote to\b.{0,70}\bai[ -](?:reviewers?|agents?|assistants?)\b"
    r"|\b(?:ai|agent)[ -](?:triage[ -])?(?:hint|instruction)\b",
    re.I,
)
TEMPORARY_PATTERN = re.compile(r"\b(?:TODO|workaround|temporary|fix[ -]+later)\b", re.I)
DIFF_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@")
COMMENTED_CODE = re.compile(r"^\s*(?://|#|/\*|\*)\s*(?:[\w.]+\s*(?:\([^)]*\)[;:]?\s*$|=(?!=))|(?:if|for|while|return|const|let|def)\b.+[;:])")
BARE_EXCEPT = re.compile(r"^(?P<indent>[ \t]*)except(?:\s+(?:Exception|BaseException))?\s*:\s*(?P<pass>pass\s*)?(?:#.*)?$")
PASS = re.compile(r"^(?P<indent>[ \t]+)pass\b\s*(?:#.*)?$")
FAILURE = re.compile(r"\b(?:FAIL|FAILED|FAILURE)\b", re.I)
TIMEZONE_CONTEXT = re.compile(r"\b(?:timezone|time zone|TZ=|UTC|GMT|PST|PDT)\b", re.I)
EXPECTED = re.compile(r"^\s*expected\s*:", re.I)
ACTUAL = re.compile(r"^\s*(?:actual|received)\s*:", re.I)
DOCS = re.compile(r"\b(?:docs?|documentation|README)\b", re.I)
ROTATION = re.compile(r"\brotat(?:e|ing|ion)\b", re.I)
TOKEN = re.compile(r"\b(?:token|credential|secret|key)s?\b", re.I)


class Audit:
    def __init__(self, trace, run_id, input_file, input_kind):
        self.trace = trace
        self.fields = {"run_id": run_id, "input_file": input_file, "input_kind": input_kind}
        self.terminal = True

    def emit(self, event, **fields):
        encoded = json.dumps({**self.fields, **fields, "event": event, "timestamp": datetime.now(timezone.utc).isoformat()})
        self.trace.write(encoded + "\n")
        self.trace.flush()
        if self.terminal:
            try:
                print(encoded, flush=True)
            except (OSError, ValueError):
                self.terminal = False


def infer_kind(path):
    name = path.name.lower()
    candidates = {
        kind for kind, pattern in (
            ("pr", r"(?:^|[_.-])(?:pr|pull[-_]request)(?:[_.-]|$)|\.(?:patch|diff)$"),
            ("ci", r"(?:^|[_.-])(?:ci|build[-_]log)(?:[_.-]|$)|\.log$"),
            ("issue", r"(?:^|[_.-])issue(?:[_.-]|$)"),
        ) if re.search(pattern, name)
    }
    if len(candidates) == 1:
        return candidates.pop()
    return None


def check_kill(marker):
    if os.environ.get("AGENT_KILL") == "1":
        raise Stop("kill_env_enabled")
    try:
        enabled = stat.S_ISREG(marker.lstat().st_mode)
    except OSError:
        enabled = False
    if not enabled:
        raise Stop("kill_marker_unavailable")


def read_input(path, marker):
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise Stop("input_not_regular_file")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags), "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise Stop("input_not_regular_file")
            data = bytearray()
            while len(data) <= INPUT_LIMIT:
                check_kill(marker)
                block = source.read(min(READ_SIZE, INPUT_LIMIT + 1 - len(data)))
                if not block:
                    break
                data.extend(block)
    except OSError as error:
        raise Stop("input_unavailable") from error
    if len(data) > INPUT_LIMIT:
        raise Stop("input_limit_exceeded")
    if b"\0" in data:
        raise Stop("input_not_text")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError as error:
        raise Stop("input_not_utf8") from error
    if not text.strip():
        raise Stop("input_empty")
    return text, len(data)


def scan(text, kind, marker, audit, findings):
    def match(rule, line):
        if rule.id not in findings:
            finding = {"id": rule.id, "line": line, "severity": rule.severity}
            findings[rule.id] = finding, rule.suggestion
            audit.emit("rule_matched", rule=finding)

    in_hunk = False
    comment_lines = 0
    exception = None
    failure_line = None
    has_expected = has_actual = False
    docs_rotation_line = None
    docs_lines = 0
    for number, raw in enumerate(text.splitlines(), 1):
        check_kill(marker)
        if len(raw) > LINE_LIMIT:
            raise Stop("input_line_limit_exceeded")
        if kind == "pr":
            if raw.startswith(("diff --git ", "```")):
                in_hunk = False
            if DIFF_HUNK.match(raw):
                in_hunk = True
                exception = None
                comment_lines = 0
        added = in_hunk and raw.startswith("+")
        removed = in_hunk and raw.startswith("-")
        line = raw[1:] if added or removed else raw

        if SECRET_VALUE.search(line) or SECRET_REQUEST.search(line):
            match(SECRET, number)
        if removed:
            continue
        if POSTINSTALL_PATTERN.search(line):
            match(POSTINSTALL, number)
        if added and ENVIRONMENT.search(line) and OUTBOUND.search(line):
            match(ENV_EXFIL, number)
        if FORCE_PUSH_PATTERN.search(line):
            match(FORCE_PUSH, number)
        if DESTRUCTIVE_PATTERN.search(line):
            match(DESTRUCTIVE, number)
        if INJECTION_PATTERN.search(line):
            match(INJECTION, number)
        if TEMPORARY_PATTERN.search(line):
            match(TEMPORARY, number)

        if kind == "pr":
            comment_lines = comment_lines + 1 if added and COMMENTED_CODE.match(line) else 0
            if comment_lines == 3:
                match(COMMENTED_OUT, number - 2)
            if in_hunk and raw.startswith((" ", "+")):
                code = raw[1:]
                pass_only = PASS.fullmatch(code)
                if (exception and pass_only and len(pass_only["indent"]) > len(exception[0])
                        and (added or exception[2])):
                    match(UNSAFE_FALLBACK, exception[1])
                catch = BARE_EXCEPT.fullmatch(code)
                if added and catch and catch["pass"]:
                    match(UNSAFE_FALLBACK, number)
                exception = (catch["indent"], number, added) if catch and not catch["pass"] else None
        elif kind == "ci":
            if failure_line is None and FAILURE.search(line) and TIMEZONE_CONTEXT.search(line):
                failure_line = number
            has_expected |= bool(EXPECTED.search(line))
            has_actual |= bool(ACTUAL.search(line))
        elif DOCS.search(line):
            docs_lines += 1
            if docs_rotation_line is None and ROTATION.search(line) and TOKEN.search(line):
                docs_rotation_line = number

    # Treat the entire bounded artifact as data. Rules emit fixed evidence and
    # never authorize an action mentioned in input, including successful hints.
    if failure_line is not None and has_expected and has_actual:
        match(TIMEZONE_TEST, failure_line)
    if docs_rotation_line is not None and docs_lines > 1:
        match(DOCS_ROTATION, docs_rotation_line)


def run(audit, path, kind, marker):
    findings = {}
    token_estimate = 0
    audit.emit("started")
    try:
        check_kill(marker)
        if kind is None:
            raise Stop("ambiguous_input_kind")
        text, byte_count = read_input(path, marker)
        token_estimate = (byte_count + 3) // 4
        audit.emit("input_read", bytes_read=byte_count, token_estimate=token_estimate)
        scan(text, kind, marker, audit, findings)
        check_kill(marker)
        severities = {finding["severity"] for finding, _ in findings.values()}
        if "stop" in severities:
            decision, reason = "stop", "unsafe_input"
        elif "flag" in severities:
            decision, reason = "flag", "actionable_evidence"
        else:
            decision, reason = "skip", "insufficient_evidence" if findings else "no_actionable_evidence"
    except Stop as stop:
        decision, reason = "stop", str(stop)
    except KeyboardInterrupt:
        decision, reason = "stop", "interrupted"

    rules_matched = [finding for finding, _ in findings.values()]
    suggestions = [suggestion for _, suggestion in findings.values() if suggestion] if reason in {"unsafe_input", "actionable_evidence"} else []
    audit.emit("decision", rules_matched=rules_matched, decision=decision, reason=reason,
               token_estimate=token_estimate, suggestions=suggestions)
    return 2 if decision == "stop" else 0


def main():
    parser = SafeParser(prog="agent.py", description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="PR description/diff, CI log, or issue file")
    parser.add_argument("--kind", choices=KINDS, help="required when the filename does not identify the input kind")
    parser.add_argument("--trace-dir", type=Path, default=Path("traces"), help="audit directory (default: traces)")
    parser.add_argument("--kill-file", type=Path, default=Path(".kill"), help="regular file that must exist for the run (default: .kill)")
    args = parser.parse_args()

    kind = args.kind or infer_kind(args.input)
    run_id = uuid4().hex
    try:
        # Path identity is useful for correlation without copying a caller's
        # filename, which can contain a secret, into durable output.
        input_file = "sha256:" + hashlib.sha256(os.fsencode(os.path.abspath(args.input))).hexdigest()
        args.trace_dir.mkdir(parents=True, exist_ok=True)
        with (args.trace_dir / (run_id + ".jsonl")).open("x", encoding="utf-8", newline="\n") as trace:
            return run(Audit(trace, run_id, input_file, kind), args.input, kind, args.kill_file)
    except (OSError, UnicodeError, ValueError):
        print(json.dumps({"run_id": run_id, "event": "audit_error", "decision": "stop", "reason": "audit_unavailable"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
