# Harness Engineering Template

A standards-based scaffold for repositories where AI coding agents do long-running work. It turns a
codebase into a place an agent can work for hours, across sessions, without losing the plot - and it
stays agent-agnostic: no vendor configuration, no tool-specific instruction file.

The model decides what to write. The harness decides when it may be called done.

## What it is built on

Two public conventions, nothing proprietary:

| Convention | Where | Why |
| --- | --- | --- |
| **AGENTS.md** | repository root | one instruction body every conforming agent reads |
| **Agent Skills** (`SKILL.md`) | `.agents/skills/<name>/` | procedures, discovered by name, loaded on demand |

Around them: scoped rules in `.agents/rules/`, persona contracts in `.agents/agents/`, JSON and
Markdown state in `.harness/`, and shell/Python scripts that are the only enforcement surface.
There is no hook manifest, no profile patch, no permissions file, and no per-agent directory.

## Quickstart

```bash
# scaffold a new project, or retrofit an existing one
/path/to/harness-engineering/scaffold.sh init --target ../my-project --name my-project --stack node
```

Then, in the new repository:

```bash
./init.sh                 # install, verify, print the start command
./scripts/status.sh       # one screen of state
./scripts/gate.sh next    # the next feature to work on
./scripts/resume.sh       # prompt to continue in a fresh conversation
```

## Scaffolder

```bash
scaffold.sh init --target <dir> [--name N] [--stack node|python|go|rust|generic] [--force]
scaffold.sh upgrade --target .        # re-render managed files you have not edited
scaffold.sh check   --target . --strict   # drift, unresolved fill markers
scaffold.sh status  --target . --json     # exit 0/1, for CI
scaffold.sh self --check              # this repo's instance matches its templates
scaffold.sh list-stacks
```

Files are recorded in `.harness/manifest.json` with a SHA-256 and one of three classes:

- **managed** - rendered from `templates/`; upgraded while the hash still matches.
- **seed** - `architecture.md`, `features.json`, `progress.md`, `CHANGELOG.md`: created once, then
  yours. Recreated only if deleted.
- **user** - never touched by the tool.

## What a scaffold contains

| Path | Subsystem | Purpose |
| --- | --- | --- |
| `AGENTS.md` | Instructions | Router: loop, rules, commands, integration pointer |
| `.agents/rules/` | Instructions | Six scoped rules, read when the task enters that domain |
| `.agents/skills/` | Instructions | bootstrap, spec-to-features, maker, checker, handoff |
| `.agents/agents/` | Instructions | maker and checker personas for runtimes that isolate subagents |
| `.harness/features.json` | State | WIP=1 backlog, schema-validated, evidence-bearing |
| `.harness/progress.md` | State | Verified state plus an append-only session log |
| `.harness/handoff.md` | State | Transfer document with a scope lock |
| `.harness/budget.json` | Control | Autonomy level, turn and time caps, context budgets |
| `.harness/decisions.md` | State | Why, and what was rejected, so it is not retried |
| `scripts/verify.sh` | Feedback | The fast sensor: one line when green, detail when red |
| `scripts/gate.sh` | Feedback | The only writer of feature status; evidence or nothing |
| `scripts/audit.sh` | Feedback | Checks the harness against its own contract |
| `scripts/check-layout.py` | Feedback | Enforces the AGENTS.md and .agents conventions |
| `scripts/sense.sh` | Feedback | Measures the context budget: sizes, dead pointers, clutter |
| `scripts/guard.py` | Control | Fail-closed pre-tool policy, host-neutral |
| `scripts/loop.py` | Control | Maker-checker loop with stop conditions the model cannot argue with |
| `docs/` | Knowledge | architecture, standards, agent integration, runbook, glossary, plans |
| `evals/` | Feedback | Deterministic trace grader plus a negative-control case |

## Three cadences

1. **Sensor** - `./scripts/verify.sh` after each meaningful change. Fast, quiet when green.
2. **Gate** - `./scripts/gate.sh` when a feature claims completion. The only writer of status.
3. **Audit** - `./scripts/audit.sh` and `./scripts/sense.sh`. Checks the harness against itself.

They answer different questions: is the code good now, may this be called done, and does the
harness still enforce anything.

## Session boundaries

The context policy is percentage-based, because a fixed token target ages badly when windows grow:
**warn at 40%** of the model window, **alert at 55%**. At the alert you run `./scripts/resume.sh`,
which writes `.harness/resume-prompt.md` — a paste-ready briefing carrying the active feature, its
verification command, the scope lock, the last session entry and the last handoff — then you reset
the conversation. Resetting is the default strategy (`context.strategy` in `.harness/config.json`);
`compact` remains available for teams that prefer it, and `scaffold.sh init --context-strategy`
records the choice. `./scripts/sense.sh --used <tokens> --window <tokens>` evaluates usage against
the thresholds, so they are executable rather than advisory.

## Autonomy ladder

`autonomy_level` in `.harness/budget.json`. Move up only when the failure you observe is structural.

| Level | Name | Adds |
| --- | --- | --- |
| 0 | manual | Instructions and a verification command |
| 1 | single-session | One feature per session, evidence gate |
| 2 | multi-session (default) | Durable state, WIP=1, handoff, regression gate |
| 3 | maker-checker loop | Independent checker, loop controller, stop conditions |
| 4 | graph | Multiple nodes, shared state, routing, human gates |

Sensor cadence is separate: `profile: full` runs every sensor after each change, `profile: gate`
runs them at acceptance only. Harness value is not monotonic in model strength, so this is a
measured choice, not a default.

## How the template stays honest

- The checked-in `AGENTS.md` and `docs/` are generated from `templates/`; `./scaffold.sh self --check`
  fails CI when the instance drifts.
- `./tests/harness-selftest.sh` proves every gate can fail: evidence-free passing, two active
  features, a malformed feature id, an over-budget entry file, a dead pointer, a missing skill, a
  nested skill, a rule without a description, a name mismatch, an edited managed file, a clobbered
  `AGENTS.md`, denied commands, and the loop stop conditions - plus two throwaway scaffolds that
  must verify clean without emitting any host-specific file.
- `./scripts/check-layout.py` is shipped into every scaffold, so the conventions are enforced in
  the projects too.
- A **consolidation pass** turns recorded events and tagged failures into proposals with stable ids
  (`docs/memory-review.md`, `.harness/reviews.json`). Accepting a proposal records the decision;
  applying it stays a gated feature. The metrics report keeps a history, so the loop can show
  whether the harness is actually improving.

## Templates you fill in

`docs/architecture.md` is a seed: it ships the layer diagram for the chosen stack, an example
boundary row, and `[NEEDS CLARIFICATION: ...]` markers where only a human or an agent with
repository context can answer. `./scaffold.sh check` reports surviving markers; `--strict` makes
them fatal in CI. `docs/harness-briefing.md` explains the concepts in one screen, and
`docs/standards.md` lists which published standards apply where.

## What this deliberately does not do

- No sandbox or container: that belongs to the host or the platform, not to a repository.
- No LLM calls of its own: the harness is files and scripts, so it cannot lie to you.
- No hosted evaluation: `evals/` is a local deterministic grader, not a leaderboard.
- No runtime detection and no vendor configuration: if a runtime needs a hook, it calls the same
  scripts. `docs/agent-integration.md` explains the four integration shapes.
- No universal numbers: turn caps, context budgets and instruction limits are starting points to
  measure and edit.

## Sources

Distilled from the two course repositories ([learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering),
[awesome-harness-engineering](https://github.com/walkinglabs/awesome-harness-engineering)) and the
public engineering literature they index, including Anthropic's long-running-agent harness reports,
OpenAI's harness engineering post, LangChain's harness anatomy, HumanLayer on instruction files and
backpressure, Manus on context engineering, and the AGENTS.md and Agent Skills documentation. Where
a number is a practitioner heuristic rather than a published measurement, this repository says so
in place.

## Status and feedback

Version 3.4.0, template flag enabled. The harness is verified by 55 self-tests, an audit, a replayable
eval and a published internal review in `docs/reviews/`. What is still missing is evidence from real
projects: if you run it, open an **Independent review** issue with the grid and the commands you used.
Disagreement with evidence is the most useful contribution this repository can receive.

## License

MIT.