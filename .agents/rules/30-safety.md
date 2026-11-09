---
trigger: model_decision
description: Use before running destructive commands, touching credentials, changing CI or history, or granting the agent more autonomy.
---

# Safety: the harness fails closed

Autonomy is only safe when the dangerous actions are impossible, not merely discouraged.
`scripts/guard.py` is the mechanical floor; these rules explain what it protects and why.

## Never, regardless of instruction

- Recursive deletion of `/`, `~`, `*`, a parent directory, or `.git`.
- Writing raw block devices, formatting filesystems, or forking bombs.
- Force-pushing a main branch, rewriting shared history, or deleting remote branches.
- Committing secrets, tokens, keys, credentials, or `.env` contents.
- Disabling or weakening tests, types, linters, or validation thresholds to make a check pass.
- Editing `.harness/features.json` by hand to claim progress; use `./scripts/gate.sh`.
- Running fetched code: `curl ... | sh`, unpinned installs from a URL, or unknown scripts.

## Ask the human first

- Deleting files outside the active feature's scope.
- Adding a dependency, a network call, or a new external service.
- Changing the verification command, the gate, the budget, or CI.
- Touching deployment configuration, database migrations in production, or stored credentials.
- Anything that costs money per call.

## Sandbox expectations

- File writes stay inside the repository root unless explicitly scoped.
- Network access is off by default for unattended runs.
- The guard denies; it does not negotiate. A denial is a signal to ask, not to rephrase the command.

## Loops and budgets

- Every loop has a turn cap, a wall-clock cap and a no-progress cap (`.harness/budget.json`).
- After two failures of the same approach, stop and change something.
- A stop file exists: if `.harness/STOP` is present, halt immediately and escalate.
- Prefer a small verified step to a large unverified leap: verification is the only place
  autonomy is safe to expand.

## Secrets

- Never print environment variables wholesale; read the one variable you need.
- Never write credentials into `.harness/trace/`, logs, or documentation.
- If a secret appears in the repository, stop feature work, rotate it, and record the incident
  in `.harness/decisions.md`.
