# Progress Log

Rewrite the **Current Verified State** block every session. Append a **Session NNN** entry at
closeout. Never delete old entries: the log is append-only so a future session can tell what
was verified when, and what was merely claimed.

## Current Verified State

- Repository root: harness-engineering (this repository)
- Standard startup path: `./init.sh`
- Standard verification path: `./scripts/verify.sh`
- Highest-priority unfinished feature: none
- Total features passing / total: 9 / 9
- Current blocker: none
- Last green verification: `./scripts/verify.sh`, `./tests/harness-selftest.sh` (47/47), `./scaffold.sh self --check`, `./scripts/audit.sh` (0/0)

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
### Session 005

- Date: 2026-11-13
- Goal: close the independent-review findings — the context guard was decorative, a vendor
  artifact had been written into the repo, prune was duplicated, and version/changelog disagreed.
- Completed: removed `.claude/` and the broken scripts; `sense.sh --check` on the
  `HARNESS_CONTEXT_USED`/`HARNESS_CONTEXT_WINDOW` contract; argv-safe `run.py` that refuses to
  execute at the alert; `closeout --hook` blocks on an alert; `wiring.sh` emits gitignored
  fragments and refuses inside the template; `prune_orphans` is single and upgrade-only;
  published `docs/reviews/2026-11-13-independent-review.md`; bumped to 3.2.0 with a changelog
  entry and D-012.
- Verification run: `./tests/harness-selftest.sh` (47/47), `./scripts/verify.sh`,
  `./scaffold.sh self --check`, `./scripts/audit.sh` (0 critical), five stack scaffolds.
- Evidence captured: F-006 to F-009 passing via the gate.
- Commits: "feat(harness): enforce context through an environment contract".
- Known risk or unresolved issue: enforcement depends on the runtime exporting usage; without it
  the policy is advisory. Evals are graded, not replayed on a real trace.
- Next best step: dogfood one real project and record friction in `docs/failure-log.md`.
