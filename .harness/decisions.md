# Decision Log

One entry per decision that a future session could otherwise re-litigate. Append only.
Keep entries short; if it needs more than 15 lines, write a page under `docs/design-docs/`
and reference it here.

The first entries are pre-seeded because every project inherits them, and a future session that
does not see them will spend an hour re-deciding.

## D-001: State lives in `.harness/`, not scattered at the root

- **Decision:** durable agent state lives under `.harness/`; the repository root is a router.
- **Why:** a fresh session must find state in one predictable place, and the entry file must stay
  small enough to load every turn.
- **Rejected alternative:** flat root files (`feature_list.json`, `progress.md`). They make the
  root a dumping ground and turn file names into per-host folklore.
- **Constraint created:** `AGENTS.md` names the exact paths; `scripts/audit.sh` fails if they vanish.

## D-002: JSON for machine-mutated state, Markdown for narrative

- **Decision:** feature state is `.harness/features.json` with a JSON Schema; progress, handoff
  and decisions are Markdown.
- **Why:** models overwrite prose far more readily than JSON structure, and a schema plus validator
  turns "please do not corrupt the backlog" into a failing check.
- **Rejected alternative:** Markdown tables as the backlog. Cheap to write, impossible to gate.

## D-003: One canonical capability tree in `.agents/`

- **Decision:** rules, skills and subagents live under `.agents/`; instructions come from a single
  `AGENTS.md`; provider-specific files are generated from `profiles/<id>.json`.
- **Why:** `.agents/skills` is the only cross-vendor convention (Codex, Antigravity, dsh all read
  it), and one content tree avoids the drift of duplicated rule bodies.
- **Rejected alternative:** per-host copies of the rule set. They diverge within a week.

## D-004: Status is written by a program, never by the model

- **Decision:** only `./scripts/gate.sh pass <id> -- <command>` may set `passing`; it runs the
  command and records command, exit code, timestamp, commit and output digest.
- **Why:** a transcript-only judge reviews the maker's intentions; an evidence-bearing gate reviews
  reality and can override any narrative.
- **Rejected alternative:** a boolean field the agent flips after "verifying" - the exact failure
  mode this harness exists to prevent.

## D-005: Sensors are profile-driven, the gate never is

- **Decision:** `.harness/config.json` `profile: full | gate` controls when sensors run.
- **Why:** harness value is not monotonic in model capability: strong models can pay more for
  sensors than the sensors return, while weaker models benefit more from them.
- **Rejected alternative:** one fixed cadence, wrong for half the projects either way.
- **Constraint created:** the independent gate is mandatory at every profile.

## D-008: Provider-driven scaffolding supersedes generated adapters

- **Date:** 2026-11-12
- **Decision:** provider knowledge lives in `profiles/<id>.json` as data; `./scaffold.sh` emits only
  the chosen provider's artifacts; generated files are recorded in `.harness/manifest.json` with a
  SHA-256 and a class (managed, seed, user).
- **Why:** v1 shipped every provider's files and a four-host table, which is context theft in a
  project that runs one agent, and impossible to keep in sync by hand.
- **Rejected alternative:** a template engine (Copier, cookiecutter). Their upgrade semantics are
  worth copying; their Python 3.10 / Git / PEP 440 ceremony is not worth adopting for a first clone.
- **Supersedes:** D-005 (generated adapters for a canonical corpus).
- **Constraint created:** `check-provider.py` and `scaffold.sh self --check` are hard gates; a
  project may not contain an artifact of a provider it did not select.

## D-009: AGENTS.md is the only instruction file

- **Date:** 2026-11-12
- **Decision:** no tool-specific instruction file ships. Providers that need one get it from their
  profile, and none of the supported providers needs one: Codex, Antigravity and dsh read
  `AGENTS.md` natively.
- **Why:** a second instruction body means two constitutions and silent precedence surprises; keeping
  one body keeps the instruction budget honest and the diff reviewable.
- **Rejected alternative:** the `CLAUDE.md` = `@AGENTS.md` import stub. It exists because Claude
  Code below 2.1.277 does not read `AGENTS.md`; with Claude Code out of scope there is no reason to
  carry a file no supported host needs.
- **Constraint created:** `audit.sh` fails if `CLAUDE.md` or `GEMINI.md` appears in the tree.

## D-010: Standards-based and provider-neutral

- **Date:** 2026-11-12
- **Decision:** the repository ships no provider-specific configuration and the scaffolder has no
  provider flag. It follows two public conventions instead: **AGENTS.md** for instructions and
  **`.agents/skills` (Agent Skills)** for procedures. Rules, personas, state and scripts are
  ordinary files; a runtime integrates by reading `AGENTS.md`, registering the skills, and calling
  `scripts/verify.sh` / `scripts/gate.sh`.
- **Why:** every provider-specific artifact (hook manifest, profile patch, agent TOML projection,
  per-host docs) is knowledge that rots at the speed of a vendor release, and it fragments one
  repository into several configurations. The portable layer is the one that survives tool churn,
  and it is the layer an industry standard can carry.
- **Rejected alternative:** keep per-provider profiles behind a flag. It works, but the repository
  still carries the knowledge and the maintenance, and the user asked for agnosticism.
- **Supersedes:** D-008 (provider-driven scaffolding) and the provider half of D-009.
- **Constraint created:** `check-layout.py` enforces the conventions; `docs/standards.md` lists
  which published standard applies where; `docs/agent-integration.md` is the single place that
  explains how any runtime binds to the repository.

## D-011: Session context policy is percentage-based with reset first

- **Date:** 2026-11-13
- **Decision:** remove the absolute 40k target and the 75% compaction default. Warn at 40% of the
  model window, alert at 55%. At the alert, `./scripts/resume.sh` generates a resume prompt
  (active feature, verification, scope lock, last session, last handoff) and the conversation is
  reset. The strategy is a project preference (`context.strategy`) with `reset` as the default.
- **Why:** frontier windows are 1M tokens and still growing, so a fixed token target is either
  wrong or immediately stale; and teams differ in whether they prefer to reset or to compact.
  Reset is the safer default because the briefing is generated from authoritative state.
- **Rejected alternative:** keep `compact_at_percent: 75` as a global default. It encodes one
  habit and one window size into a template meant for many projects.
- **Constraint created:** `sense.sh --used/--window` evaluates the thresholds; `closeout.sh`
  regenerates the prompt; `scaffold.sh init --context-strategy reset|compact` records the choice.

## D-012: Context enforcement is an environment contract, not a promise

- **Date:** 2026-11-13
- **Decision:** the guard reads `HARNESS_CONTEXT_USED` and `HARNESS_CONTEXT_WINDOW`. Three scripts
  enforce it — `sense.sh --check`, `run.py` (refuses to execute at the alert), `closeout.sh --hook`
  (cannot close past the alert). Without the variables the policy is advisory, and the documentation
  says so.
- **Why:** a threshold nobody can evaluate is decoration. A previous version claimed enforcement
  while the wrapper called a flag that did not exist; the review caught it. The environment
  contract is the smallest interface any runtime can satisfy without shipping vendor configuration.
- **Rejected alternative:** parse the runtime's session log. It is per-vendor, brittle, and would
  reintroduce exactly the coupling D-010 removed.
- **Constraint created:** any new enforcement must name its artefact source and prove, in the
  self-test, that it blocks when the threshold is crossed.

## D-013: Anything the user must edit is a seed, never managed

- **Date:** 2026-11-30
- **Decision:** `config.json`, `budget.json` and `arch-rules.json` are created once and then owned by
  the project; `upgrade` never overwrites them and `check` never reports them as drift.
- **Why:** the scaffold tells the user to edit the commands. A class that treats that edit as
  corruption makes the first real session fail a gate for doing the right thing.
- **Rejected alternative:** keep them managed and add a whitelist of "allowed edits". That requires
  parsing intent, and it is exactly the kind of check that lies.
- **Constraint created:** template defaults for these files never propagate after creation; changes
  must be documented in the changelog and applied by hand.

## D-014: Upgrade merges, it never guesses

- **Date:** 2026-11-30
- **Decision:** `upgrade` three-way merges managed files using `.harness/baseline/` as the base. A
  clean merge is written in place; a conflict leaves the user's file untouched and writes
  `<file>.new`. `--force` overwrites and `--dry-run` previews.
- **Why:** before this, any locally edited managed file was silently skipped, so an upgraded project
  kept stale harness files and `upgrade` stopped being useful after the first edit.
- **Rejected alternative:** in-place conflict markers. They break the project silently when the host
  parses the file, and the user may never notice.
- **Constraint created:** the baseline is local (gitignored), so a fresh clone cannot merge until it
  has been upgraded once; the runbook says so.

## D-015: Context signals are optional telemetry, never a core metric

- **Date:** 2026-11-30
- **Decision:** `context.warn` and `context.alert` are recorded only when a runtime exports
  `HARNESS_CONTEXT_USED`. They never feed the delivery metrics, and their absence is reported as
  "not reported", not as "healthy".
- **Why:** the harness cannot observe a context window; only the runtime can. Making a signal that
  is silent by default part of the core metrics would produce false confidence, and tying the
  schema to one vendor's reporting would undo the provider-neutral design.
- **Rejected alternative:** infer usage from transcript size. It is a guess, and a wrong one at
  exactly the moment it matters.

## D-016: The consolidation pass proposes, it never edits

- **Date:** 2026-11-30
- **Decision:** `consolidate.py` reads the event ledger, failure metadata, decisions and metrics and
  writes `docs/memory-review.md`. Applying a proposal stays a normal gated change.
- **Why:** a self-improvement loop that can rewrite its own rules is indistinguishable from a model
  grading itself. Proposals plus a human or agent review keep the improvement auditable.
- **Constraint created:** failure-log entries carry a machine-readable `meta` comment, otherwise
  attribution cannot be counted.

## D-017: Proposals have stable ids and a decision ledger

- **Date:** 2026-11-30
- **Decision:** every consolidation proposal gets an id derived from its content, stored in
  `.harness/reviews.json` with first/last seen and an open/accepted/rejected status. Acceptance is
  recorded, never applied; the change still goes through a feature and the gate. The pass runs
  automatically at closeout only when enough new events accumulated.
- **Why:** a review that regenerates and forgets cannot converge: the same proposal would reappear
  forever and "accepted" would mean nothing. Stable ids make the loop auditable and the due check
  keeps it cheap.
- **Rejected alternative:** auto-applying accepted proposals to rule files. It removes the review
  step that makes the loop trustworthy.
- **Constraint created:** a proposal id is content-addressed, so materially changing a proposal
  creates a new one; the old entry keeps its decision as history.

## D-018: Context is a local policy, not recorded telemetry

- **Date:** 2026-11-30
- **Decision:** the harness enforces the warn/alert thresholds (exit code, resume prompt, refused
  command) and records nothing about context usage. Context events are removed from the ledger and
  the metrics. D-015 is superseded.
- **Why:** usage is exported by the runtime and already visible to the user, who also owns the
  thresholds. Recording it adds an event type and a metrics row with no decision attached, and its
  absence would be indistinguishable from a healthy session.
- **Rejected alternative:** keeping it as optional telemetry. Optional telemetry that is silent by
  default still invites reading silence as health, and the enforcement path already carries the
  signal that matters.
- **Constraint created:** a runtime that does not export usage gets an advisory policy, stated as
  such; nothing in the harness depends on the number.

