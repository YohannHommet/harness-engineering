# How this harness works

Read this when you need to change the harness itself, not when you are doing feature work.
The operating rules live in `AGENTS.md` and `.agents/rules/`; this document explains the
machinery behind them and the trade-offs already decided.

## The claim

A capable model fails on real engineering work for environmental reasons: the task was
underspecified, the repository did not carry the needed context, the environment was not
reproducible, no check could contradict the model, or nothing survived the session. Each of
those maps to a subsystem, and each subsystem here is a file plus a command rather than a
paragraph of advice.

| Subsystem | What it is here | What fails without it |
| --- | --- | --- |
| Instructions | `AGENTS.md` router, `.agents/rules/` | Wrong stack, invented conventions, ignored constraints |
| Tools | shell, git, the scripts in `scripts/` | Agent cannot verify anything it does |
| Environment | lockfiles, pinned runtime, `init.sh` | Every session re-learns how to start |
| State | `.harness/` | Work is forgotten, features silently regress |
| Feedback | `verify.sh`, `gate.sh`, CI | Agent declares victory it cannot prove |

Feedback is the subsystem with the highest return per unit of effort. If you only improve one
thing, make `./scripts/verify.sh` faster and more honest.

## The three cadences

1. **Sensor** - `./scripts/verify.sh` after each meaningful change. Fast, quiet on success.
2. **Gate** - `./scripts/gate.sh` when a feature claims completion. Records evidence; the only
   way status changes.
3. **Audit** - `./scripts/audit.sh` on a schedule and in CI. Checks the harness against itself.

They are deliberately separate. A sensor answers "is the code good right now?". A gate answers
"may this be called done?". An audit answers "does this harness still enforce anything?".

## Sensor profiles

`.harness/config.json` has one key you should actually think about:

- `profile: full` runs every sensor after each change. Correct for smaller models, unfamiliar
  codebases, and safety-critical work. Costs tokens and wall-clock time.
- `profile: gate` runs sensors only at acceptance while keeping the independent gate. Correct
  when the model is strong enough that continuous sensors buy nothing.

This exists because harness value is not monotonic in model capability. Measured on an
acceptance-test suite, a cost-optimized model improved from 3/10 to 10/10 with a full harness,
while a frontier model scored 10/10 with or without it and the harness cost roughly seven times
more. What changes with model strength is *when* the sensors run, not *whether* an independent
gate exists. Measure it for your model instead of assuming.

## The autonomy ladder

`.harness/budget.json` sets `autonomy_level`:

| Level | Name | What the harness adds |
| --- | --- | --- |
| 0 | manual | Instructions and a verification command only |
| 1 | single-session | One feature per session, evidence gate |
| 2 | multi-session | Durable state, WIP=1, handoff, regression gate (default) |
| 3 | maker-checker loop | Independent checker, loop controller with stop conditions, ratchet |
| 4 | graph | Multiple nodes over shared state, routing, human approval gates |

Move up only when the failure you see is structural. Adding a graph to fix a vague task
statement buys complexity and no reliability.

## The loop layer

`./scripts/loop.py` exists so the loop can stop without the model's cooperation. It owns round
count, no-progress detection, the blocker flag and the human sentinel (`.harness/STOP`).
Exit codes: 0 continue, 10 success, 11 rounds exhausted, 12 no progress, 13 blocked, 14 sentinel.

The maker and checker are separate roles with separate contracts
(`.agents/skills/maker`, `.agents/skills/checker`). The checker must run in a fresh context and
must not see the maker's reasoning: a model reviewing its own transcript grades its own
intentions. The maker may run commands; what it may not do is decide that it passed.

## Session boundaries

A long session degrades before the window is full. The policy is percentage-based, not absolute:
40% is the warning, 55% the alert. At the alert, `./scripts/resume.sh` writes a resume prompt
(feature, verification command, scope lock, last session, last handoff) and the conversation is
reset. The strategy is configurable per project (`context.strategy`: `reset` or `compact`);
resetting is the default because it keeps the window clean and the state authoritative.

## Artificial constraints worth knowing

- **JSON for machine-mutated state, Markdown for narrative.** A model is far less likely to
  overwrite JSON structure than prose, so feature state is JSON with a schema and a validator,
  while progress and handoff are Markdown.
- **Status is written by a program, not by the model.** `gate.sh pass` executes the verification
  itself. This is the difference between "evidence attached" and "evidence claimed".
- **One capability tree, per-provider projections.** `AGENTS.md` and `.agents/` are the source
  of truth. `profiles/<id>.json` declares what the chosen host reads, and `./scaffold.sh` emits
  only that. `./scaffold.sh check` fails when a forbidden artifact appears or a required one
  goes missing.
- **No codebase map in the entry file.** The entry file carries procedures and commands because
  they change behavior. Repository overviews mostly cost tokens; when an agent needs a map,
  `.agents/skills/harness-bootstrap` generates one as an opt-in artifact.

## Agent integration

The repository follows two public conventions and ships no vendor configuration:
`AGENTS.md` for instructions and `.agents/skills` (Agent Skills) for procedures. Rules and
personas are ordinary Markdown next to them; state is JSON and Markdown under `.harness/`.

Any runtime integrates in four steps: read `AGENTS.md`, register `.agents/skills`, call
`./scripts/verify.sh` as the sensor and `./scripts/gate.sh` as the completion gate, and optionally
bind `./scripts/loop.py` for unattended loops. The details, including the limits to respect, are in
`docs/agent-integration.md`. Nothing in this repository branches on which agent is running.

## Ablation: how to remove a component

Every harness component encodes an assumption about what the model cannot do. Assumptions go
stale. Once a month:

1. Record `.harness/quality.md`.
2. Remove exactly one component (a rule, a sensor phase, a checklist).
3. Run the verification suite and one real task.
4. Compare. If nothing degraded, the component was overhead. If something did, restore it.

The failure log in `docs/failure-log.md` is the input to this: attribute every failure to a
subsystem before deciding what to strengthen.

## Attribution and priors

Design decisions above are grounded in published engineering reports and in the two course
repositories this template was distilled from. Where a number is a house heuristic rather than a
published measurement, this template says so. The session thresholds (warn 40%, alert 55% of the
model's window) are a working policy, not a vendor recommendation: adjust them in
`.harness/config.json` after observing your own sessions, and record why in `.harness/decisions.md`.