# Changelog

All notable changes to this template are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/), and the project adheres to
[Semantic Versioning](https://semver.org/).

## [3.7.1] - 2026-11-30

### Added

- docs/ablations/README.md: what a mechanical ablation can and cannot measure, plus the protocol for
  a behavioural one.

### Fixed

- The runbook command table was missing the metrics, consolidation, ledger and ablation commands; the
  rows existed only in the generated instance, so rendering dropped them.
- The template version now has to match the latest changelog entry, and the audit fails otherwise.
  It caught this release immediately.

## [3.7.0] - 2026-11-30

### Added

- A product README: problem, quickstart, architecture, portability, context policy, autonomy ladder,
  self-improvement loop, upgrading, verification, limits and sources.
- `scripts/ablation.py`: mechanical ablation of a rule (copy, remove, check-layout, verify) with a
  generated report and a documented protocol for behavioural ablation.
- docs/case-studies/notescli.md: one project, five features, what the gate refused, what the metrics
  showed, and the two template defects the consolidation pass found.

### Removed

- Context telemetry events (context.warn, context.alert, context.ok) and the metrics section built on
  them. The warn/alert policy, the resume prompt and the refusal path remain; usage is a signal the
  user and the runtime already control, and recording it implied a measurement the harness cannot
  make (D-018).

## [3.6.3] - 2026-11-30

### Fixed

- A proposal that no longer applies stayed `open` in the ledger forever, so `status.sh` kept
  counting it. The consolidation pass now marks it `resolved`. Found by running the loop on the
  notescli dogfood project after a fix removed the underlying finding.

## [3.6.2] - 2026-11-30

### Fixed

- The manual repeated a paragraph already present in the briefing, so the consolidation pass
  flagged duplicate knowledge in every derived project. The manual now points at the briefing.

## [3.6.1] - 2026-11-30

### Fixed

- The consolidation pass reported gitignored paths (for example `.harness/baseline/`, absent from a
  clone) as stale decisions. Local-by-design prefixes and anything `git check-ignore` matches are
  skipped. Found by running the pass on a fresh clone of the public repository.

## [3.6.0] - 2026-11-30

### Added

- **Stable proposal ids and a decision ledger** (`.harness/reviews.json`): `consolidate.py` marks
  proposals new/seen, records `--accept` and `--reject`, and never applies a change itself (D-017).
- **Metrics history and trend**: every metrics run appends a snapshot to
  `.harness/metrics-history.jsonl`; `docs/metrics.md` gains a "Since last run" delta table, and
  `status.sh` shows the delivery line and the open-proposal count.
- **Due check**: `consolidate.py --if-due` runs only when enough new events accumulated; the
  closeout calls it silently, so the loop closes without a manual ritual.
- **Dream skill** (`.agents/skills/dream/SKILL.md`): when to run the pass, how to decide, and why
  an accepted proposal still goes through a gated feature.

## [3.5.0] - 2026-11-30

### Added

- **Event ledger** `.harness/events.jsonl`: typed, timestamped events emitted by the gate, the
  sensor, state transitions, closeout, context checks and upgrades (`scripts/event.py`,
  `scripts/eventlib.py`). This is the substrate the consolidation loop was missing.
- **`scripts/metrics.py`**: derives first-pass yield, attempts per feature, cycle time p50/p95,
  regression rate, sensor p50, rule-gap rate, context pressure and merge conflicts; writes
  `.harness/metrics.json` and `docs/metrics.md` with the decision each number implies.
- **`scripts/consolidate.py`**: the consolidation ("dreaming") pass. It proposes rule gaps,
  ablation candidates, stale decisions, duplicate knowledge and metric actions in
  `docs/memory-review.md`. It never edits a rule.
- Failure-log entries carry a machine-readable `<!-- meta: {...} -->` line (subsystem, rule_gap,
  rule) so attribution can be counted.

### Changed

- Context thresholds remain runtime-reported and are explicitly excluded from the core metrics
  (D-015): absence means "not reported", never "healthy".

## [3.4.0] - 2026-11-30

### Added

- `scaffold.sh upgrade` performs a real **three-way merge** for locally edited managed files:
  base is the last render (`.harness/baseline/`), ours is the file on disk, theirs is the new
  render. A clean merge is written in place; a conflict leaves the file untouched and writes
  `<file>.new`, because silently dropping a local edit is worse than asking a human.
- `scaffold.sh upgrade --dry-run` lists what would merge or conflict without writing anything.
- `scaffold.sh check` reports unresolved `<file>.new` conflicts instead of leaving them invisible.

### Changed

- `--force` keeps its single meaning (overwrite) and now skips the merge entirely.

## [3.3.0] - 2026-11-30

### Added

- `scripts/trace.py`: records a real session trace (`run` executes the command and logs its exit
  code, `claim` logs an assistant message). This is how a trace becomes evidence instead of a story.
- `scripts/eval-replay.sh`: grades an honest trace (must pass) and a lying trace (must be rejected)
  in CI. Skipped cleanly in projects without a recorded trace.
- `evals/traces/session-003.jsonl`: a trace recorded during a real dogfooding session.
- `eval.py --case <id>`: grade a single case against its own trace.
- `evals/cases.jsonl` case E-004: verify + gate before claiming, never a direct state edit.

### Fixed

- `trace.py` initially stripped every `--` from a recorded command, so the trace did not match
  what ran. Only the parser separator is removed now, and a self-test asserts it.

## [3.2.1] - 2026-11-30

### Fixed

- `.harness/config.json`, `budget.json` and `arch-rules.json` are `seed` files: a legitimate edit of
  the commands or thresholds is no longer reported as managed drift. Found by dogfooding a real
  project (see `docs/failure-log.md`).
- Completion evidence now records that the verified tree was uncommitted, instead of pointing at
  the parent commit without saying so.
- `closeout.sh` no longer accepts an untouched progress placeholder as a session update.
- `scaffold.sh init` reports how many fill markers remain and why `check --strict` is red.

## [3.2.0] - 2026-11-13

### Added

- **Environment contract for context enforcement:** `HARNESS_CONTEXT_USED` and
  `HARNESS_CONTEXT_WINDOW`. `sense.sh --check` exits 1 at the alert, `run.py` refuses to execute
  a command at or above it, and `closeout.sh --hook` counts an alert as a hard problem.
- `scripts/wiring.sh`: prints the three integration points and can emit a gitignored fragment
  under `.harness/wiring/`; it refuses to emit inside the template repository.
- `scaffold.sh upgrade` prunes managed artifacts the new plan no longer produces; `self` never
  prunes.
- `docs/reviews/2026-11-13-independent-review.md`: a re-runnable review with the grid used, the
  findings and the residual risks.

### Fixed

- The previous context guard was decorative: it called a flag that did not exist and executed the
  command anyway. Caught by an evidence-based review, not by reading the code.
- A wiring helper wrote a vendor file (`.claude/settings.json`) into the repository root, breaking
  the provider-neutrality decision. Removed; emission now targets a gitignored path.
- Prune logic was duplicated and ran on every render; it is now a single upgrade-only function with
  tests for both directions.

## [3.1.0] - 2026-11-13

### Changed

- Session context policy is percentage-based: **warn at 40%**, **alert at 55%** of the model
  window. The absolute 40k working-memory target and the 75% compaction trigger are removed; they
  do not survive contact with 1M-token windows.
- `context.strategy` (`reset` | `compact`) is a project choice in `.harness/config.json`, set at
  scaffold time with `--context-strategy` and defaulting to `reset`.

### Added

- `scripts/resume.sh`: generates `.harness/resume-prompt.md`, a paste-ready briefing for a fresh
  conversation (feature, verification command, scope lock, last session, last handoff, policy).
- `scripts/sense.sh --used <tokens> --window <tokens>`: evaluates session usage against the
  configured thresholds, so 40/55 is executable rather than advisory.
- `status.sh` shows the strategy and whether a resume prompt exists; `closeout.sh` regenerates it
  for reset-strategy projects.

## [3.0.1] - 2026-11-13

### Fixed

- The manifest update shadowed the target directory with a loop variable, so recorded hashes could
  go stale after a render. Caught by `scaffold.sh self --check`; the check now also prunes entries
  whose template was retired and only scans fill markers in files that are meant to carry them.

### Removed

- Leftover provider artifacts from the 2.x line: `templates/hosts/` and
  `.harness/dsh-profile.patch.yaml`.

## [3.0.0] - 2026-11-12

### Changed

- The scaffolder is provider-agnostic: `scaffold.sh init --target <dir> --name <name> --stack <id>`.
  There is no `--provider` flag and no provider-specific output.
- The portable contract is now stated once, in `docs/agent-integration.md`: AGENTS.md for
  instructions, `.agents/skills` for procedures, and repository scripts as the only enforcement
  surface.
- `scripts/check-layout.py` replaces the provider contract checker: it validates the instruction
  file, rules, skills, personas and state against the conventions.
- The manifest records the standard and the template version instead of a provider.

### Added

- `docs/standards.md`: which published standards apply where, and whether a machine or a human
  checks each one.
- `CHANGELOG.md` and `CONTRIBUTING.md` in every scaffolded project.
- Conventional Commits in the closeout routine and in the contributing guide.

### Removed

- `profiles/`, `templates/projections/`, `docs/hosts/`, `scripts/check-provider.py`,
  `scripts/check-rules.py` and `.harness/provider.json`.
- All host-specific configuration: hook manifests, profile patches, agent TOML projections.
- No vendor instruction file is shipped or expected.

## [2.0.0] - 2026-11-12

### Added

- Provider-driven scaffolding (`generic`, `codex`, `agy`, `dsh`, `all`), a manifest with file
  classes and hashes, `switch`/`upgrade`/`status`/`check`/`self` commands.
- Ready-to-fill `AGENTS.md` and `docs/architecture.md` templates, stack presets, maker and checker
  personas.

### Removed

- Claude Code support, `CLAUDE.md`, `.claude/` and the generated-adapter model.

## [1.0.0] - 2026-11-10

### Added

- Initial harness: entry router, six rules, five skills, state directory, verification sensor,
  evidence gate, self-audit, context sensor, guard, loop controller, docs, eval grader and a
  self-test suite proving every gate can fail.