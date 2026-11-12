# Agent integration

This repository is agent-agnostic by construction. It ships no vendor configuration, no hook
files, no profile patches and no tool-specific instruction file. It relies on two public
conventions instead.

## The two conventions

| Convention | Where | What it gives an agent |
| --- | --- | --- |
| **AGENTS.md** (agents.md) | repository root | one instruction body: the loop, the rules, the commands, the pointers |
| **Agent Skills** (SKILL.md) | `.agents/skills/<name>/SKILL.md` | procedures, discovered by name, loaded on demand |

Around them, this repository adds three things that are ordinary files, readable by any agent:

- `.agents/rules/*.md` - scoped rules with a `description` in frontmatter; read them when the task
  enters that domain.
- `.agents/agents/*.md` - persona contracts (maker, checker) for runtimes that isolate subagents.
- `.harness/` - JSON and Markdown state: features, progress, handoff, budget, decisions, traces.

## What a runtime has to do

Four integration shapes, in increasing order of effort. Any one of them is enough to start.

1. **Read the instructions.** Load `AGENTS.md` at session start. Every conforming agent does this.
2. **Register the skills.** If the runtime discovers skills, point it at `.agents/skills`. Skills are
   flat: one directory per skill, one `SKILL.md` each, `name` matching the folder.
3. **Run the sensors.** Call `./scripts/verify.sh` after changes and `./scripts/gate.sh pass` to
   claim completion. This is the part that makes the harness enforce rather than advise.
4. **Bind the loop.** For unattended work, have the runtime invoke `./scripts/loop.py next` /
   `record` and respect its exit codes. Nothing about this is host-specific.

If a runtime offers hooks, wire them to the same scripts: a pre-execution check to
`scripts/guard.py`, a post-edit check to `scripts/audit.sh --fast`, and a turn-end check to
`scripts/closeout.sh --hook`. The repository does not ship those configs, because they are a
runtime concern and they drift; the scripts are the stable interface. `./scripts/wiring.sh` prints
the three integration points and can emit a local fragment under `.harness/wiring/` (gitignored).

## Context enforcement: the environment contract

A percentage policy is only enforceable if something exports the current usage. The contract is
two integers:

| Variable | Meaning | Fallback |
| --- | --- | --- |
| `HARNESS_CONTEXT_USED` | tokens used by the current conversation | unset means advisory only |
| `HARNESS_CONTEXT_WINDOW` | the model window | `.harness/config.json` `context.window_tokens` |

Three scripts honour it, and they are the only enforcement surface:

- `scripts/sense.sh --check` — exits 1 at the alert threshold, prints a warning between warning
  and alert, exits 0 below. Cheap enough for a pre-command hook.
- `scripts/run.py -- <command>` — runs a command, refuses to run it at or above the alert, and
  exits 2 with the instruction to run `scripts/resume.sh` and reset. `--require-context` makes a
  missing `HARNESS_CONTEXT_USED` fatal instead of advisory.
- `scripts/closeout.sh --hook` — counts a context alert as a hard problem at turn end, so a
  session cannot be closed past the alert.

If the runtime cannot export usage, the policy degrades to advisory — that is stated, not hidden.

## What is deliberately absent

- No vendor instruction file, no hook manifest, no profile fragment, no permissions file.
- No attempt to detect which agent is running. The repository behaves identically everywhere.
- No duplicated rule bodies. If a runtime needs a different mechanism, it calls the same scripts.

## Limits to respect

- `AGENTS.md` is 32 KiB-bounded on the strictest chain and this one targets under 6 KiB.
- Skill descriptions are always-on context in most runtimes: keep them under 200 characters and
  front-load the trigger.
- Rules carry a `description`; some runtimes also read an optional `trigger` field. Absent it,
  treat the description as the trigger.
- Skills are discovered one level deep. Do not nest `SKILL.md` files.