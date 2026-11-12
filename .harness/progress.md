# Progress Log

Rewrite the **Current Verified State** block every session. Append a **Session NNN** entry at
closeout. Never delete old entries: the log is append-only so a future session can tell what
was verified when, and what was merely claimed.

## Current Verified State

- Repository root: harness-engineering (this repository)
- Standard startup path: `./init.sh`
- Standard verification path: `./scripts/verify.sh`
- Highest-priority unfinished feature: none
- Total features passing / total: 4 / 5
- Current blocker: none
- Last green verification: `./scripts/verify.sh`, `./tests/harness-selftest.sh` (36/36), `./scripts/resume.sh --check`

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
### Session 004

- Date: 2026-11-13
- Goal: replace the absolute context target and the 75% compaction default with a policy that fits
  million-token windows, and make reset the preferred strategy.
- Completed: percentage thresholds (warn 40%, alert 55%); `context.strategy` per project
  (`reset` default, `compact` available) with `scaffold.sh init --context-strategy`;
  `scripts/resume.sh` generating `.harness/resume-prompt.md`; `sense.sh --used/--window`
  evaluation; status and closeout wired to the policy; rule, entry file, briefing, manual, runbook,
  readmes and changelogs updated.
- Verification run: `./tests/harness-selftest.sh` (36/36), `./scripts/verify.sh`,
  `./scripts/sense.sh --used 600000 --window 1000000` (exit 1 as expected).
- Evidence captured: F-005 passing via the gate.
- Commits: "feat(context)!: percentage thresholds and reset-first resume prompt".
