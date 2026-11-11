# Progress Log

Rewrite the **Current Verified State** block every session. Append a **Session NNN** entry at
closeout. Never delete old entries: the log is append-only so a future session can tell what
was verified when, and what was merely claimed.

## Current Verified State

- Repository root: harness-engineering (this repository)
- Standard startup path: `./init.sh`
- Standard verification path: `./scripts/verify.sh`
- Highest-priority unfinished feature: none
- Total features passing / total: 4 / 4
- Current blocker: none
- Last green verification: `./scripts/verify.sh` and `./tests/harness-selftest.sh` (27/27)

## Session Log

### Session 001

- Date: 2026-11-10
- Goal: scaffold the harness and prove the gates can fail.
- Verification run: `./scripts/verify.sh` and `./tests/harness-selftest.sh` (16/16).
- Evidence captured: F-001 passing via the gate.

### Session 002

- Date: 2026-11-12
- Goal: make installation provider-specific.
- Completed: provider profiles, manifest, scaffolder commands, per-host docs, provider contract
  checker, provider matrix tests.
- Verification run: `./tests/harness-selftest.sh` (28/28).
- Evidence captured: F-002 and F-003 passing via the gate.

### Session 003

- Date: 2026-11-12
- Goal: remove provider-specific configuration and make the repository standards-based and
  agent-agnostic.
- Completed: deleted `profiles/`, `templates/projections/`, `docs/hosts/`,
  `scripts/check-provider.py` and `scripts/check-rules.py`; the scaffolder is now
  `init --target --name --stack` with no provider flag; added `scripts/check-layout.py`,
  `docs/agent-integration.md`, `docs/standards.md`, `CHANGELOG.md` and `CONTRIBUTING.md`;
  guard, links and stacks made host-neutral; the fresh-start README and architecture were rewritten.
- Verification run: `./tests/harness-selftest.sh` (27/27), `./scripts/verify.sh`,
  `./scripts/check-layout.py`, `./scaffold.sh self --check`.
- Evidence captured: F-004 passing via the gate.
- Commits: "harness!: remove provider-specific configuration, adopt AGENTS.md + .agents standards".
- Known risk or unresolved issue: the conventions are young; `templates/` is the single place to
  adapt when they change. A runtime that wants hooks must wire them to the same scripts locally.
- Next best step: scaffold a real project with `--stack` and record integration friction in
  `docs/failure-log.md`.
