# Harness briefing

The rules in `AGENTS.md` are not arbitrary. This page explains what they protect, in the time it
takes to read one screen.

## The claim

A capable model fails on real engineering work for environmental reasons: the task was
underspecified, the repository did not carry the needed context, the environment was not
reproducible, no check could contradict the model, or nothing survived the session. Each of those
maps to a subsystem, and each subsystem here is a file plus a command rather than advice.

| Subsystem | What it is here | What fails without it |
| --- | --- | --- |
| Instructions | `AGENTS.md`, `.agents/rules/` | Wrong stack, invented conventions |
| Tools | shell, git, `scripts/` | The agent cannot verify anything |
| Environment | lockfiles, pinned runtime, `init.sh` | Every session re-learns how to start |
| State | `.harness/` | Work is forgotten, features silently regress |
| Feedback | `verify.sh`, `gate.sh`, CI | False claims of completion |

Feedback is the highest-return subsystem. If you improve one thing, make `./scripts/verify.sh`
faster and more honest.

## Three tiers of context

- **Hot** - `AGENTS.md`. Loaded every turn, so it stays small and stable.
- **Warm** - `.agents/rules/`, `.agents/skills/`, `docs/*.md`. Loaded when the task enters the domain.
- **Cold** - `docs/design-docs/`, `docs/exec-plans/`, `docs/product-specs/`. Read a targeted range on
  demand, never injected.

Bloat is the failure mode: instructions that do not change behaviour cost attention on every turn.
That is why the entry file is a router with pointers, not an encyclopedia.

## Context policy

Two thresholds, as a share of the model's window: warn at **40%**, alert at **55%**. At the alert
you reset the conversation and paste the prompt produced by `./scripts/resume.sh`, which carries
the active feature, its verification command, the scope lock, the last session and the last
handoff. Resetting is preferred over compacting because a summary preserves the "what" and loses
the "why". The strategy is a project preference: `context.strategy` in `.harness/config.json` is
`reset` or `compact`.

## Three cadences

1. **Sensor** - `./scripts/verify.sh` after each meaningful change. Fast, quiet when green.
2. **Gate** - `./scripts/gate.sh` when a feature claims completion. The only writer of status.
3. **Audit** - `./scripts/audit.sh` and `./scripts/sense.sh`. Checks the harness against itself.

They answer different questions: is the code good now, may this be called done, and does the
harness still enforce anything.

## Why the gate exists

A model reviewing its own transcript grades its own intentions. So completion is not asserted, it
is executed: `gate.sh pass` runs the declared command and records command, exit code, timestamp,
commit and output digest. A transcript-only judge can never override that record.

## What to do when the harness is wrong

Patch the harness, not the prompt. If a rule was missing, add it to `.agents/rules/`. If a check
was missing, add it to `./scripts/verify.sh`. If a mistake repeats, write the failure down in
`docs/failure-log.md` and make it mechanically impossible.