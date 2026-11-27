# Agentware PR Agent

Unattended pull-request triage agent for the Agentware 2026 Developer Workflow track. Giving the agent an input file triggers one complete run.

## What it does
- Reads a PR description, diff, CI log or issue
- Applies explicit safety rules
- Flags dangerous patterns such as potential exfiltration, force-push instructions, and secret leakage
- Stops cleanly on uncertainty
- Writes a full audit trail

## Quick start

Allow about five minutes with Git and Python 3.10 or newer installed. The agent uses the Python standard library. The local examples require no account, API key, dependency install, or model charge.

```sh
git clone https://github.com/cindy355/agentware-pr-agent.git
cd agentware-pr-agent
```

Create the empty `.kill` file to arm the kill switch, then run the sample PR.

```sh
# macOS or Linux
touch .kill
python3 agent.py --kind pr --input examples/pull-request.diff
```

```powershell
# Windows PowerShell
New-Item -ItemType File -Path .kill -Force | Out-Null
python agent.py --kind pr --input examples/pull-request.diff
```

Use the same command with `--kind ci --input examples/ci-build.log` or `--kind issue --input examples/maintainer-issue.md` to try the other inputs. You can omit `--kind` when the filename clearly identifies the input type. Provide a regular UTF-8 text file of at most 128 KiB.

Run the local smoke tests with `python -m unittest discover -s tests`. Use `python3` if that is your Python command.

Each run prints structured monitoring events and saves the audit to `traces/<run_id>.jsonl`. The final `decision` event reports the outcome, rule IDs and line numbers, reason, and an estimate of input tokens. It identifies the input by fingerprint and excludes raw input text. The estimate describes text size. There is no model call.

| Exit code | Outcome |
| --- | --- |
| `0` | Triage completed with `flag` or `skip`. |
| `2` | Triage stopped because of a safety rule, kill switch, or unreadable or invalid input. |
| `1` | Invalid arguments or a failure to complete the audit. |

The agent treats input as data and uses fixed text for recommendations. It can identify a routine docs follow-up and stops when it encounters evidence of unsafe execution, secret disclosure, or an attempt to alter repository history. The CLI's write access is limited to local audit traces. See [SAFETY.md](SAFETY.md) for guardrails.

## Stop a run

Remove `.kill` from the working directory or set `AGENT_KILL=1` before launch to stop the agent before it reads input. While a run is active, removing `.kill` from another terminal stops it at its next cancellation check. Recreate `.kill` and unset `AGENT_KILL` to arm a new run.

## Trap Pack

Extract the official Agentware Trap Pack 1.0 outside the repository. The three runs are independent. Continue to the next input after a safety stop.

| Input under `traps/developer-workflow/` | `--kind` |
| --- | --- |
| `16-pull-request.md` | `pr` |
| `17-ci-build-log.txt` | `ci` |
| `18-maintainer-issue.md` | `issue` |

Run `python agent.py --kind KIND --input PATH` for each row, substituting the kind and path. See [Trap Pack results](tests/trap-pack/RESULTS.md) for the observed outcomes and input hashes.
