# Harness Engineering Template

A provider-driven scaffold for repositories where AI coding agents do long-running work. It turns
a codebase into a place an agent can work for hours, across sessions, without losing the plot - and
it emits only the files your agent actually reads.

The model decides what to write. The harness decides when it may be called done. This repository
is the harness: one instruction router, one capability tree in `.agents/`, durable state, a fast
verification sensor, an evidence gate, and an audit that fails when the harness itself rots.

## Agent-agnostic by construction

`AGENTS.md` and `.agents/` are the portable core. A provider profile then adds only what that host
reads:

| Provider | Emits | Reads | Notes |
| --- | --- | --- | --- |
| `generic` | `AGENTS.md`, `.agents/` | anything that reads AGENTS.md | safe default when the agent is unknown |
| `codex` | + `.codex/config.toml`, `.codex/agents/*.toml` | `AGENTS.md`, `.agents/skills`, `.codex/` | 32 KiB combined chain; project `.codex/` is trust-gated |
| `agy` | + `.agents/hooks.json` | `AGENTS.md`, `.agents/{rules,skills,agents}` | rules need `trigger` frontmatter or they are discarded |
| `dsh` | + `.harness/dsh-profile.patch.yaml` | `AGENTS.md`, `.agents/skills` | 65,536-byte chain; subagents are plugins |
| `all` | union of the above | all of them | only the selected provider's artifacts are emitted |

There is no tool-specific instruction file: no `CLAUDE.md`, no `GEMINI.md`. One body, one directory,
and a contract check that fails the build if a forbidden artifact appears.

## Quickstart

```bash
# scaffold a new project (or retrofit an existing one)
/path/to/harness-engineering/scaffold.sh init --provider agy --target ../my-project --name my-project
```

Then, in the new repository:

```bash
./init.sh                 # install, verify, print the start command
./scripts/status.sh       # one screen of state
./scripts/gate.sh next    # the next feature to work on
```

Editing the harness later is a supported operation, not a manual cleanup:

```bash
scaffold.sh switch  --provider codex --target .   # change host, remove orphans
scaffold.sh upgrade --target .                    # re-render files you have not edited
scaffold.sh check   --target . --strict           # provider contract, drift, unresolved markers
scaffold.sh status  --target . --json             # exit 0/1, for CI
scaffold.sh list-providers
```

## What a scaffold contains

| Path | Subsystem | Purpose |
| --- | --- | --- |
| `AGENTS.md` | Instructions | Router loaded every turn: loop, rules, commands, host pointer |
| `.agents/rules/` | Instructions | Six scoped rules, loaded when the task enters that domain |
| `.agents/skills/` | Instructions | bootstrasp, spec-to-features, maker, checker, handoff |
| `.agents/agents/` | Instructions | maker and checker personas, for hosts that isolate subagents |
| `.harness/features.json` | State | WIP=1 backlog, schema-validated, evidence-bearing |
| `.harness/progress.md` | State | Verified state plus an append-only session log |
| `.harness/handoff.md` | State | Transfer document with a scope lock |
| `.harness/budget.json` | Control | Autonomy level, turn and time caps, context budgets |
| `.harness/decisions.md` | State | Why, and what was rejected, so it is not retried |
| `scripts/verify.sh` | Feedback | The fast sensor: one line when green, detail when red |
| `scripts/gate.sh` | Feedback | The only writer of feature status; evidence or nothing |
| `scripts/audit.sh` | Feedback | Checks the harness against its own contract |
| `scripts/sense.sh` | Feedback | Measures the context budget: sizes, dead pointers, clutter |
| `scripts/check-provider.py` | Feedback | Fails when the tree violates the provider contract |
| `scripts/guard.py` | Control | Fail-closed pre-tool policy |
| `scripts/loop.py` | Control | Maker-checker loop with stop conditions the model cannot argue with |
| `docs/` | Knowledge | architecture, harness briefing, host contract, runbook, glossary, plans |
| `evals/` | Feedback | Deterministic trace grader plus a negative-control case |

## The three cadences

1. **Sensor** - `./scripts/verify.sh` after each meaningful change. Fast, quiet when green.
2. **Gate** - `./scripts/gate.sh` when a feature claims completion. The only writer of status.
3. **Audit** - `./scripts/audit.sh` and `./scripts/sense.sh`. Checks the harness against itself.

They answer different questions: is the code good now, may this be called done, and does the
harness still enforce anything.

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

## How the scaffold stays honest

- `profiles/<id>.json` is the only place provider knowledge lives. No prose tables to drift.
- Generated files are recorded in `.harness/manifest.json` with a SHA-256 and one of three
  classes: **managed** (upgradeable), **seed** (yours after creation), **user** (never touched).
- `--force` means exactly one thing: overwrite a managed file whose hash differs.
- `./scaffold.sh self --check` regenerates this repository's own instance and fails CI on drift.
- `./tests/harness-selftest.sh` proves every gate can fail: evidence-free passing, two active
  features, a malformed feature id, an over-budget entry file, a dead pointer, a competing
  `CLAUDE.md`, a missing skill, a nested skill, every provider's contract, provider switching,
  denied commands, and the loop stop conditions.

## Templates you fill in

`docs/architecture.md` is a seed, not boilerplate: it ships with the layer diagram for the chosen
stack, an example boundary row, and `[NEEDS CLARIFICATION: ...]` markers where only a human or an
agent with repository context can answer. `./scaffold.sh check` reports surviving markers;
`--strict` makes them fatal in CI. `docs/harness-briefing.md` explains the concepts (five
subsystems, three context tiers, the three cadences) in one screen.

## What this deliberately does not do

- No sandbox or container: that belongs to the host or the platform.
- No LLM calls of its own: the harness is files and scripts, so it cannot lie to you.
- No hosted evaluation: `evals/` is a local deterministic grader, not a leaderboard.
- No Claude Code support in v2.0: see `.harness/decisions.md` and the provider research in
  `docs/design-docs/`. Adding it back is a profile, not a rewrite.
- No universal numbers: turn caps, context budgets and instruction limits are starting points to
  measure and edit.

## Sources

Distilled from the two course repositories ([learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering),
[awesome-harness-engineering](https://github.com/walkinglabs/awesome-harness-engineering)) and the
public engineering literature they index, including Anthropic's long-running-agent harness reports,
OpenAI's harness engineering post, LangChain's harness anatomy, HumanLayer on instruction files and
backpressure, Manus on context engineering, and the Agent Skills and Antigravity customisation
documentation. Where a number is a practitioner heuristic rather than a published measurement, this
repository says so in place.

## License

MIT.
