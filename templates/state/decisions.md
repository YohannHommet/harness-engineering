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
- **Why:** harness value is not monotonic in model capability. A measured case shows a
  cost-optimized model improving 3/10 to 10/10 with a full harness while a frontier model scored
  10/10 either way at roughly seven times the cost.
- **Rejected alternative:** one fixed cadence, wrong for half the projects either way.
- **Constraint created:** the independent gate is mandatory at every profile.
## D-006: Context policy is percentage-based, and reset is the default

- **Decision:** warn at 40% of the model window, alert at 55%; at the alert, generate a resume
  prompt and reset the conversation. The strategy is per project (`context.strategy`: `reset` or
  `compact`) and defaults to `reset`.
- **Why:** absolute token targets age badly when windows grow, and compaction keeps the "what" while
  losing the "why". A fresh conversation plus a precise briefing beats a summary, and the briefing
  is reproducible because it is generated from state.
- **Rejected alternative:** a fixed 40k working-memory target with compaction at 75%. It assumes a
  window size the project does not control and forces one habit on every team.
- **Constraint created:** `scripts/sense.sh` evaluates usage against the configured thresholds;
  `closeout.sh` regenerates the resume prompt so the next session never starts from memory.
