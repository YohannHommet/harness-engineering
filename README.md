# Harness Engineering Template

**Agents forget, drift, and declare victory. This template makes the harness, not the model, decide
when work is done.**

**Site:** https://yohannhommet.github.io/harness-engineering/

A standards-based scaffold for repositories where AI coding agents do long-running work. It ships
only what every agent already reads — `AGENTS.md` and Agent Skills — so the same repository works
with Claude Code, Codex, Cursor, Antigravity, dsh, or any runtime that follows those conventions.
No vendor configuration, no per-agent directory, no hook manifest.

## Table of contents

- [The problem](#the-problem)
- [What you get](#what-you-get)
- [Quickstart](#quickstart)
- [How it works](#how-it-works)
- [Portability](#portability)
- [Context: a local policy, not telemetry](#context-a-local-policy-not-telemetry)
- [Autonomy ladder](#autonomy-ladder)
- [Self-improvement loop](#self-improvement-loop)
- [Upgrading](#upgrading)
- [Verifying the template itself](#verifying-the-template-itself)
- [Case study](#case-study)
- [What it deliberately does not do](#what-it-deliberately-does-not-do)
- [Status and limits](#status-and-limits)
- [Contributing](#contributing)
- [Sources](#sources)

## The problem

A capable model fails on real engineering work for environmental reasons, not intelligence reasons:

1. The task was underspecified, or the repository did not carry the context it needed.
2. The environment was not reproducible, so every session re-learned how to start.
3. No check could contradict the model, so "done" meant "the agent said so".
4. Nothing survived the session, so the next one repeated the same mistakes.

This repository turns each of those into a file plus a command. The model still decides what to
write; the harness decides when it may be called done.

## What you get

```
my-project/
├── AGENTS.md                 # the router: loop, rules, commands, integration
├── init.sh                   # bootstrap, verify, print the start command
├── .agents/
│   ├── rules/                # six scoped rules, read when the task enters that domain
│   ├── skills/               # procedures: bootstrap, spec-to-features, maker, checker, handoff, dream
│   └── agents/               # maker and checker personas
├── .harness/
│   ├── features.json         # WIP=1 backlog, schema-validated, evidence-bearing
│   ├── progress.md           # verified state + append-only session log
│   ├── handoff.md            # transfer document with a scope lock
│   ├── budget.json           # autonomy level, turn/time caps, context budgets
│   ├── decisions.md          # why, and what was rejected
│   ├── events.jsonl          # typed history: the substrate for metrics
│   └── reviews.json          # consolidation proposals and their decisions
├── scripts/
│   ├── verify.sh             # the sensor: one line when green
│   ├── gate.sh               # the only writer of feature status
│   ├── audit.sh              # the harness checking itself
│   ├── state.py              # single authority over features.json
│   ├── metrics.py            # first-pass yield, cycle time, regressions
│   ├── consolidate.py        # the consolidation pass
│   └── guard.py              # fail-closed pre-tool policy
├── docs/                     # architecture, standards, runbook, glossary, plans, case studies
├── evals/                    # deterministic trace grader + negative control
└── tests/                    # the project's own smoke and unit tests
```

| Subsystem | Lives in | Fails without it |
| --- | --- | --- |
| Instructions | `AGENTS.md`, `.agents/rules/`, `.agents/skills/` | Wrong stack, invented conventions, ignored constraints |
| Tools | shell, git, `scripts/` | The agent cannot verify anything it does |
| Environment | lockfiles, pinned runtime, `init.sh` | Every session re-learns how to start |
| State | `.harness/` | Work is forgotten, features silently regress |
| Feedback | `verify.sh`, `gate.sh`, CI | The agent declares victory it cannot prove |

The full map is in `docs/harness.md`; the short version is `docs/harness-briefing.md`.

## Quickstart

Requires bash, git and Python 3 (standard library only). No package to install.

```bash
git clone https://github.com/YohannHommet/harness-engineering
cd harness-engineering

# a new project
./scaffold.sh init --target ../my-project --name my-project --stack node

# or retrofit an existing checkout
./scaffold.sh init --target ../existing-repo --name existing-repo
```

Then, in the project:

```bash
./init.sh                  # install, verify, print the start command
./scripts/status.sh        # one screen of state, no guessing
./scripts/gate.sh next     # the next feature to work on
./scripts/verify.sh        # the sensor: green in one line
```

The work loop is: understand → plan → implement → **verify** → deliver. `AGENTS.md` tells the agent
the same thing on every session, whichever agent it is.

## How it works

```
   AGENTS.md ──> agent ──> edits ──> ./scripts/verify.sh ──> red? fix it
      ^                                   │
      │                                   v
      └──── durable state <── ./scripts/gate.sh ──> evidence or nothing
             .harness/            (the only writer of "passing")
```

Three cadences, three different questions:

| Cadence | Command | Question it answers |
| --- | --- | --- |
| Sensor | `./scripts/verify.sh` | Is the code good right now? |
| Gate | `./scripts/gate.sh` | May this be called done, with evidence? |
| Audit | `./scripts/audit.sh`, `./scripts/sense.sh` | Does the harness still enforce anything? |

The gate is deliberately hostile to optimism:

```console
$ ./scripts/gate.sh pass F-001 -- ./scripts/verify.sh
[PASS] F-001 is passing with recorded evidence (commit 2e393c1, log .harness/trace/verify-F-001-....log)

$ ./scripts/gate.sh check
OK: gate invariants hold
```

If the command exits non-zero, no evidence is recorded, the feature stays open, and the harness says
so. Status is never hand-edited: `state.py` is the only writer, and it rejects a passing feature
without evidence.

## Portability

| Shipped | Not shipped |
| --- | --- |
| `AGENTS.md` (the emerging cross-vendor convention) | Any vendor's settings file |
| `.agents/skills/<name>/SKILL.md` (Agent Skills) | A hook manifest or permission profile |
| Plain Markdown and JSON | A hidden config directory |
| Shell and Python scripts | A dependency on an SDK |

A runtime that understands `AGENTS.md` needs nothing else. A runtime that needs hooks can call the
same scripts — `docs/agent-integration.md` describes the four integration shapes, including the
"no native mechanism" case where the agent simply runs the commands itself.

## Context: a local policy, not telemetry

Session length is a percentage of the model window, because a fixed token target ages badly when
windows grow: **warn at 40%**, **alert at 55%**.

- At the warning, finish the thought, update state, prepare the reset.
- At the alert, `./scripts/resume.sh` writes a paste-ready briefing and you reset the conversation.
  Resetting is the default strategy; `compact` remains available for teams that prefer it.

The thresholds are executable rather than advisory: `sense.sh --check` exits 1 at the alert,
`run.py` refuses to execute, and `closeout.sh --hook` counts the alert as a hard problem. The
runtime exports `HARNESS_CONTEXT_USED` and `HARNESS_CONTEXT_WINDOW`; the harness never guesses them.

**Usage is not recorded.** It is a signal you and your runtime already control, so it does not enter
the event ledger or the metrics. If a runtime does not export it, the policy stays advisory and says
so — it does not pretend to be healthy.

## Autonomy ladder

`autonomy_level` in `.harness/budget.json`. Move up only when the failure you observe is structural,
not when the model feels ready.

| Level | Name | What it adds |
| --- | --- | --- |
| 0 | manual | Instructions and a verification command |
| 1 | single-session | One feature per session, evidence gate |
| 2 | multi-session (default) | Durable state, WIP=1, handoff, regression gate |
| 3 | maker-checker loop | Independent checker, loop controller, stop conditions |
| 4 | graph | Multiple nodes, shared state, routing, human gates |

Sensor cadence is separate: `profile: full` runs every sensor after each change; `profile: gate`
runs them at acceptance only. Harness value is not monotonic in model strength, so this is a
deliberate per-project choice.

## Self-improvement loop

The harness records what happens and turns it into decisions, without editing itself:

1. **Events.** Gate runs, state transitions, verification runs, failures and upgrades append typed
   records to `.harness/events.jsonl`.
2. **Metrics.** `./scripts/metrics.py` derives first-pass yield, attempts per feature, cycle time,
   regression rate, sensor duration and rule-gap rate into `.harness/metrics.json` and
   `docs/metrics.md`, with a history and a delta since the last run.
3. **Consolidation.** `./scripts/consolidate.py` proposes rule gaps, ablation candidates, stale
   decisions, duplicate knowledge and metric actions in `docs/memory-review.md`. Every proposal has
   a stable id in `.harness/reviews.json`; `--accept` / `--reject` records the decision.
4. **Application.** An accepted proposal is not applied by the script. It becomes a feature, goes
   through the gate, and lands like any other change. A loop that can rewrite its own rules is a
   model grading itself.

The pass runs by itself at closeout only when enough new events accumulated (`--if-due`), so the
loop closes without a ritual.

## Upgrading

`./scaffold.sh upgrade --target .` re-renders the template and three-way merges your local edits:
base is the last render, ours is your file, theirs is the new render. A clean merge is written in
place; a conflict leaves your file untouched and writes `<file>.new`, because silently dropping a
local edit is worse than asking a human. `--dry-run` shows what would happen, `--force` overwrites.

Artifacts are recorded in `.harness/manifest.json` with one of three classes: **managed** (rendered,
merged on upgrade), **seed** (created once, then yours), **user** (never touched). `.harness/baseline/`
is local, so a fresh clone can merge only after one upgrade.

## Verifying the template itself

- `./scaffold.sh self --check` fails when the checked-in `AGENTS.md` and `docs/` drift from
  `templates/`.
- `./tests/harness-selftest.sh` proves every gate can fail: evidence-free passing, two active
  features, a malformed id, an over-budget entry file, a dead pointer, a missing skill, an edited
  managed file, a clobbered `AGENTS.md`, denied commands, the loop stop conditions, the merge paths,
  the event ledger and the consolidation ledger — plus throwaway scaffolds that must verify clean.
- `./scripts/audit.sh` checks the harness against its own contract.
- `./scripts/ablation.py` measures which rules are mechanically load-bearing by removing each
  one from a copy. Today none are: the enforcement lives in the scripts, the rules guide the model.
- `./evals/` replays a recorded trace and rejects a lying one.

The template is its own instance: this repository runs the harness it ships.

## Case study

[docs/case-studies/notescli.md](docs/case-studies/notescli.md) follows a small CLI through five
features across several sessions: what the gate refused, what the metrics showed, and the two
template defects the consolidation pass found in its own output.

## What it deliberately does not do

- **No sandbox or container.** That belongs to the host or the platform, not to a repository.
- **No LLM calls of its own.** The harness is files and scripts, so it cannot lie to you.
- **No hosted evaluation.** `evals/` is a local deterministic grader, not a leaderboard.
- **No runtime detection, no vendor configuration.** If a runtime needs a hook, it calls the same
  scripts.
- **No universal numbers.** Turn caps, context thresholds and instruction limits are starting points
  to measure and edit.

## Status and limits

Template flag enabled; MIT licensed. The template is verified by its own suite, an audit, a replayable
eval and a dated review in `docs/reviews/`.

What is still missing, honestly: one small case study is not field evidence, no external review has
been done, and the consolidation loop has only run on a handful of sessions. If you run it, open an
**Independent review** issue with the grid and the commands you used. Disagreement with evidence is
the most useful contribution this repository can receive.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Changes to `templates/` are rendered into this repository
by `./scaffold.sh self`; a change that only edits the instance will fail `self --check` in CI.

## Sources

Distilled from the two course repositories ([learn-harness-engineering](https://github.com/walkinglabs/learn-harness-engineering),
[awesome-harness-engineering](https://github.com/walkinglabs/awesome-harness-engineering)) and the
public engineering literature they index, including Anthropic's long-running-agent harness reports,
OpenAI's harness engineering post, LangChain's harness anatomy, HumanLayer on instruction files and
backpressure, Manus on context engineering, and the AGENTS.md and Agent Skills documentation. Where
a number is a practitioner heuristic rather than a published measurement, this repository says so
in place.

## License

MIT — see [LICENSE](LICENSE).