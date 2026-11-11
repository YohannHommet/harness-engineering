# Progress Log

Rewrite the **Current Verified State** block every session. Append a **Session NNN** entry at
closeout. Never delete old entries: the log is append-only so a future session can tell what
was verified when, and what was merely claimed.

## Current Verified State

- Repository root: harness-engineering (this repository)
- Standard startup path: `./init.sh`
- Standard verification path: `./scripts/verify.sh`
- Highest-priority unfinished feature: none (3/3 passing)
- Total features passing / total: 3 / 3
- Current blocker: none
- Last green verification: `./scripts/verify.sh` plus `./tests/harness-selftest.sh` (28/28)

## Session Log

### Session 001

- Date: 2026-11-10
- Goal: scaffold the harness template and prove the gates can fail.
- Completed: entry file, six rules, five skills, state directory, gate/audit/sense/status/verify/
  closeout scripts, guard, loop controller, adapter sync for four hosts, docs, eval grader,
  self-test suite, CI workflow.
- Verification run: `./scripts/verify.sh` and `./tests/harness-selftest.sh` (16/16 checks).
- Evidence captured: F-001 passing via `./scripts/gate.sh pass` (commit 14332f1).
- Commits: initial scaffold, then F-001 evidence.
- Known risk or unresolved issue: the smoke test is a placeholder; host adapters were generated
  rather than provider-specific.
- Next best step: make installation provider-specific.

### Session 002

- Date: 2026-11-12
- Goal: replace the single-install model with a provider-driven scaffolder and a single
  instruction body.
- Completed: provider profiles as data (`profiles/*.json`), renderer with hard failure on unknown
  placeholders, `scaffold.sh` with init/switch/upgrade/check/status/self/list-providers, manifest
  with file classes and hashes, per-provider contracts (`docs/hosts/*.md`), ready-to-fill
  `AGENTS.md` and `architecture.md` templates, stack presets, maker/checker personas, provider
  contract checker, derived-project CI, provider matrix and switch tests. Removed the Claude Code
  adapter, `CLAUDE.md`, `.claude/` and the generated-adapter model.
- Verification run: `./tests/harness-selftest.sh` (28/28), `./scripts/verify.sh`,
  `./scaffold.sh self --check`, `./scripts/check-provider.py`.
- Evidence captured: F-002 and F-003 passing via the gate at commit 7b153f8.
- Commits: "harness: provider-driven scaffolding with a single AGENTS.md body".
- Known risk or unresolved issue: Codex hook generation is documented rather than emitted because
  the project format is not stable enough; `install.sh` is a shim.
- Next best step: dogfood a real project with `--provider agy` and record friction in
  `docs/failure-log.md`.
