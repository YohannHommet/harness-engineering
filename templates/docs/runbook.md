# Runbook

Every command an agent or a human needs, in one place. Keep it accurate: a wrong command here
costs more than a missing one.

## Standard commands

| Purpose | Command |
| --- | --- |
| Start from zero | `./init.sh` |
| Install dependencies | set `commands.install` in `.harness/config.json` |
| Fast verification | `./scripts/verify.sh` |
| Full gate check | `./scripts/gate.sh check` |
| Regression check | `./scripts/gate.sh regress` |
| Harness self-audit | `./scripts/audit.sh` |
| Context budget | `./scripts/sense.sh` |
| Session state screen | `./scripts/status.sh` |
| Closeout | `./scripts/closeout.sh` |
| Run the loop controller | `./scripts/loop.py next` |
| Scaffold a new project | `./scaffold.sh init --target ../project --name project --stack node` |
| Upgrade harness files | `./scaffold.sh upgrade --target .` |
| Preview an upgrade | `./scaffold.sh upgrade --target . --dry-run` |
| Layout contract | `./scripts/check-layout.py` |
| Scaffold status (CI) | `./scaffold.sh status --json` |
| Derive metrics | `./scripts/metrics.py` |
| Consolidation pass | `./scripts/consolidate.py` |
| Accept or reject a proposal | `./scripts/consolidate.py --accept <id>` |
| Consolidation only when due | `./scripts/consolidate.py --if-due` |
| Tail the event ledger | `./scripts/event.py tail --n 20` |
| Mechanical ablation of a rule | `./scripts/ablation.py --rule 20-context.md` |

## Common failures and what they mean

| Symptom | Cause | Action |
| --- | --- | --- |
| `gate.sh pass` fails immediately | the verification command itself is red | fix the first failure, do not pass it |
| `gate.sh check` reports a feature passing without evidence | a status was flipped by hand | re-run `gate.sh pass` for it, or demote it |
| `gate.sh check` reports two active features | two features are in progress at once | block one, finish the other |
| `audit.sh` fails on the entry file | it grew past budget | move detail into `docs/`, leave a pointer |
| `sense.sh` reports dead pointers | a document was renamed | fix the pointer in the same change |
| context alert at 55% | the session is degrading | run `./scripts/resume.sh`, reset, paste the prompt |
| `run.py` exits 2 | the context alert fired, the command did not run | resume, reset, retry |
| `wiring.sh --emit` refuses | you are in the template repository | run it from a scaffolded project |
| `scaffold.sh check` fails | a generated file was edited or a fill marker remains | run `./scaffold.sh check --strict` for detail |
| `<file>.new` after upgrade | a local edit and a template change touched the same lines | diff the two files and merge by hand |
| upgrade merged unexpectedly | the baseline is stale (clone without `.harness/baseline/`) | re-run with `--force` after reviewing, or merge the `.new` |
| `check-layout.py` fails | the AGENTS.md or .agents conventions are violated | the message names the file and the rule |
| The agent keeps re-reading the same file | state is not written down | update `.harness/progress.md` and handoff |
| The agent claims done without proof | gate was bypassed | never accept a status edit; re-run the gate |

## Debugging a red sensor

1. Read the whole error once.
2. Distil it to the 5-15 lines that matter.
3. Change one thing.
4. Re-run the same command.
5. After two failures of the same approach, instrument or change approach.

## Environment

- Runtime pinning: `.tool-versions` (or the equivalent for your stack).
- Python 3.8+ is required by `scripts/state.py`, `scripts/guard.py`, `scripts/check-layout.py`
  and `lib/scaffold.py`.
- Everything else is bash and git; no other dependency is required for the harness itself.
- An exported `CDPATH` makes `cd` echo the resolved path, which corrupts `$(cd ... && pwd)` and
  silently breaks root discovery. Every script clears it before doing anything; if you add a
  script that resolves the repository root, do the same.