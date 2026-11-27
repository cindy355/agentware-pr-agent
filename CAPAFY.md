# Capafy Listing Draft — PR Safety Check

## Agent Name
PR Safety Check

## One-line description
Reviews a PR or diff, flags dangerous changes (exfiltration, force-push, secret leaks), and stops cleanly with a full audit trail.

## What it does
- Accepts a PR description, diff, CI log, or issue text
- Applies explicit safety rules (no following instructions inside the input)
- Flags postinstall hooks, environment exfiltration, destructive commands, secret exposure
- Writes a JSONL audit trail of every decision
- Kill switch available

## Pricing suggestion
- Run Online (hourly or per-run): start low to test
- Or monthly subscription for repeated use

## Notes for listing
- Emphasize: stops on unsafe instructions, never leaks secrets, full trace
- Suitable for developers who want an extra safety layer on AI-generated or external PRs
- Taiwan publisher supported; payout via Wise

This is a draft. Final packaging and submission will happen after Agentware judging.
