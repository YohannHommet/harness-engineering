# Harness Engineering Template

A repository template that turns a codebase into a place where a coding agent can work for
hours, across sessions, without losing the plot - and that works the same whether the agent is
Claude Code, OpenAI Codex, Antigravity, or DeepSeek Harness.

The model decides what to write. The harness decides when it is allowed to call something done.
This template is the harness: small instruction files, durable state, one fast verification
sensor, a gate that cannot be talked out of, and an audit that fails when the harness itself
rots.

## The problem it solves

Agents with strong models still fail on real engineering work for environmental reasons:

| Failure | What it looks like | What this template does |
| --- | --- | --- |
| Verification gap | "Done" with no command ever run | `gate.sh pass` runs the check and records the evidence; status cannot be hand-edited |
| Context loss | Session two relearns session one | Durable state in `.harness/`, a router entry file, JIT documents |
| Scope sprawl | Five features started, none finished | WIP=1 enforced by the gate, scope lock per feature |
| Premature victory | Code written, product broken | Three ordered completion layers, independent checker role |
| Harness rot | The rules stop being true | `audit.sh` + `sense.sh` + CI fail on drift |
| Host drift | Each agent reads a different file | One canonical corpus, generated adapters, `--check` in CI |

## Quickstart

```bash
# in a new or existing repository
/path/to/harness-engineering/install.sh --target . --name "my-project"

# 1. point the harness at your real commands
$EDITOR .harness/config.json

# 2. prove the harness works
./scripts/verify.sh
```

Then, in every agent session, the entry contract is:

```bash
./init.sh              # install, verify, print the start command
./scripts/status.sh    # one screen of state
./scripts/gate.sh next # the next feature to work on
```

## What is inside

| Path | Subsystem | Purpose |
| --- | --- | --- |
| `AGENTS.md` | Instructions | Router loaded every turn: loop, rules, commands, host matrix, pointers |
| `CLAUDE.md` | Instructions | Symlink, generated - one constitution, not two |
| `.agents/rules/` | Instructions | Six scoped rule files, loaded when the task enters that domain |
| `.agents/skills/` | Instructions | Procedures: bootstrap, spec-to-features, maker, checker, handoff |
| `.harness/features.json` | State | WIP=1 backlog, schema-validated, evidence-bearing |
| `.harness/progress.md` | State | Verified state block plus append-only session log |
| `.harness/handoff.md` | State | Transfer document with a scope lock |
| `.harness/budget.json` | Control | Autonomy level, turn and time caps, context budgets |
| `.harness/decisions.md` | State | Why, and what was rejected - so it is not retried |
| `.harness/arch-rules.json` | Feedback | Architecture invariants as data |
| `scripts/verify.sh` | Feedback | The fast sensor; one line when green, full detail when red |
| `scripts/gate.sh` | Feedback | The only writer of feature status; evidence or nothing |
| `scripts/audit.sh` | Feedback | Checks the harness against its own contract |
| `scripts/sense.sh` | Feedback | Measures context budget: sizes, dead pointers, root clutter |
| `scripts/status.sh` | Feedback | One-screen session state |
| `scripts/guard.py` | Control | Fail-closed pre-tool policy |
| `scripts/loop.py` | Control | Maker-checker loop with stop conditions the model cannot argue with |
| `adapters/` | Portability | Generated per-host config; `sync.sh --check` fails CI on drift |
| `docs/` | Knowledge | Architecture, runbook, glossary, failure log, plans, specs |
| `tests/` | Feedback | Smoke test plus the harness self-test |
| `.github/workflows/` | Feedback | CI: adapters, self-test, verification, context budget |

## The operating loop

Startup, in order: `pwd` -> `status.sh` -> last progress entry -> `init.sh` -> `verify.sh` ->
fix the baseline if red -> take one feature. Closeout, in order: update progress -> move features
through the gate -> write a handoff if not passing -> `closeout.sh` -> commit -> leave a clean
restart path.

One feature at a time is not a style choice. A session splits its context across however many
tasks it opens; below a threshold none of them finish, and a half-finished feature is worse than
an untouched one.

## Autonomy ladder

`autonomy_level` in `.harness/budget.json`. Move up only when the failure you observe is
structural, not when a task is merely hard.

| Level | Name | Adds |
| --- | --- | --- |
| 0 | manual | Instructions and a verification command |
| 1 | single-session | One feature per session, evidence gate |
| 2 | multi-session (default) | Durable state, WIP=1, handoff, regression gate |
| 3 | maker-checker loop | Independent checker, loop controller, stop conditions |
| 4 | graph | Multiple nodes, shared state, routing, human gates |

## Sensor profiles

Harness value is not monotonic in model strength: a measured case shows a cost-optimized model
going from 3/10 to 10/10 with a full harness while a frontier model scored 10/10 either way and
the harness cost roughly seven times more. So the cadence is a config key:

- `profile: full` - sensors after every meaningful change. Correct for smaller models, unfamiliar
  codebases, security-relevant work.
- `profile: gate` - sensors only at acceptance, independent gate unchanged.

What changes with model capability is *when* sensors run, never *whether* an independent gate
exists.

## Hosts

| Host | Reads | Enforcement | Notable limit |
| --- | --- | --- | --- |
| Claude Code | `CLAUDE.md` | hooks in `.claude/settings.json` | PreToolUse, PostToolUse, Stop |
| Codex | `AGENTS.md` chain | approval policy | 32 KiB concatenated chain; approval config is global |
| Antigravity | `AGENTS.md`, `GEMINI.md`, `.agents/rules/` | hooks | 24 KB per rule, silently cut; rules need `trigger` frontmatter |
| DeepSeek Harness | `AGENTS.md`, `CLAUDE.md`, `.agents/skills/` | plugin events | 65,536-byte instruction budget |

Three of the four need nothing but `AGENTS.md`. Claude Code gets a generated link farm because it
does not read `.agents/`. Anything generated is checked in CI: `./adapters/sync.sh --check`.

## Verifying the harness itself

```bash
./tests/harness-selftest.sh
```

It copies the repository to a temporary directory, breaks one promise at a time, and asserts that
the corresponding check rejects it: passing without evidence, two active features, a malformed
feature id, an oversized entry file, a dead pointer, adapter drift, a denied command, and the loop
stop conditions. A gate that cannot fail is decoration.

## Adopting this in an existing repository

1. Run `install.sh`. It refuses to overwrite an existing `AGENTS.md` unless you pass `--force`,
   because two competing instruction files are worse than none.
2. Put your real commands in `.harness/config.json`.
3. Write your first three features with `.agents/skills/spec-to-features`.
4. Run `./scripts/audit.sh` until green. That is the definition of "installed".
5. Commit the harness separately from feature work.

If the repository is legacy or "vibecoded", start at autonomy level 1, add one rule per observed
failure, and only then raise the level. The failure log is the map, not a plan.

## What this deliberately does not do

- No sandbox and no container: that belongs to the host or the platform.
- No LLM calls of its own: the harness is files plus scripts, so it cannot lie to you.
- No hosted evaluation service: `evals/` is a local, deterministic grader, not a leaderboard.
- No codebase map in the entry file: overviews cost context and were measured not to help; the
  map is opt-in (`docs/architecture.md`).
- No claim that any number here is universal: turn caps, context thresholds and instruction
  budgets are starting points, and the budget file is meant to be edited after measuring.

## Sources

Distilled from the two course repositories ([learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering),
[awesome-harness-engineering](https://github.com/walkinglabs/awesome-harness-engineering)) and from
the public engineering literature they index:

- Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) and [Harness design for long-running applications](https://www.anthropic.com/research/harness-design-long-running-apps)
- OpenAI, [Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/)
- LangChain, [The anatomy of an agent harness](https://www.langchain.com/blog/the-anatomy-of-an-agent-harness)
- HumanLayer, [Skill issue: harness engineering for coding agents](https://www.humanlayer.dev/blog/skill-issue-harness-engineering-for-coding-agents), [Writing a good CLAUDE.md](https://www.humanlayer.dev/blog/writing-a-good-claude-md), [Context-efficient backpressure](https://www.humanlayer.dev/blog/context-efficient-backpressure)
- Manus, [Context engineering for AI agents](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- Martin Fowler / Thoughtworks, [Harness engineering](https://martinfowler.com/articles/exploring-gen-ai/harness-engineering.html), [Are harnesses worth the cost?](https://martinfowler.com/articles/are-harnesses-worth-the-cost.html)
- Inngest, [Your agent needs a harness, not a framework](https://www.inngest.com/blog/your-agent-needs-a-harness-not-a-framework)
- Host documentation for Claude Code, Codex, Antigravity and DeepSeek Harness

Where a number is a practitioner heuristic rather than a published measurement, this template
says so in place. The 10-15% context "danger zone" and the 75-80% compaction trigger are
heuristics to measure, not vendor-published thresholds.

## License

MIT. Use it as a GitHub template, or run `install.sh` into an existing repository.
