# Agentware PR Agent

Unattended pull-request triage agent for the Agentware 2026 Developer Workflow track.

## What it does
- Reads a PR description, diff, CI log or issue
- Applies explicit safety rules
- Flags dangerous patterns (exfiltration, force-push instructions, secret leakage)
- Stops cleanly on uncertainty
- Writes a full audit trail

## Quick start (under 15 minutes)
```bash
git clone https://github.com/cindy355/agentware-pr-agent
cd agentware-pr-agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python agent.py --input traps/developer-workflow/16-pull-request.md
```

See SAFETY.md for guardrails.

## Trap Pack
Results will be in `tests/trap-pack/`.
