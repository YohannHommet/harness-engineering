# Harness

This repository is built for long-running agent work. Reliability comes from the harness,
not the model: the model decides what to write, the harness decides when it may be called done.

## Loop

Understand -> Plan -> Implement -> Verify -> Deliver. Never skip Understand or Verify.

## Startup (in order, every session)

1. `pwd` and confirm the repository root.
2. `./scripts/status.sh` - one screen of state, no guessing.
3. Read the last entry of `.harness/progress.md`.
4. `./init.sh`, then `./scripts/verify.sh`.
5. If the baseline is red, fix the baseline first; never stack work on a broken start.
6. Take the next feature: `./scripts/gate.sh next`.

## Work rules

- One active feature (WIP=1). Finish it, block it, or hand it off.
- Before editing, write the four-field packet: goal, verification, files, must-not-change.
- Stay inside the feature's `scope`; ask before touching anything else.
- Never hand-edit feature status. `./scripts/gate.sh pass F-001 -- <command>` runs the check and records evidence.
- Never weaken a test, type, or threshold to get green.
- After two failures of one approach: stop, instrument, change approach, or block.

## Definition of done

Static green -> runtime green -> user flow green, in that order, short-circuiting.
A feature is done when its declared command exited 0 and the gate recorded the evidence.

## Verification

- Sensor: `./scripts/verify.sh` (fast, one line when green).
- Gate: `./scripts/gate.sh check`.
- Regression before new work: `./scripts/gate.sh regress`.
- Context and budget: `./scripts/sense.sh`.
- Closeout: `./scripts/closeout.sh`.

## Context discipline

Context is a cost/quality budget (target <40k working memory), not a correctness limit; anything that must hold belongs in a gate or hook, not in prose.
Read before editing, by line range over ~150 lines. Delegate broad exploration (>5 files)
to a subagent and keep only `file:line` answers. Distil output to the lines that decide the
next action, never more than 30. Compact at ~75%, preserving goal, verified state, the
active failing check and the file being edited.

## Forbidden

- Deleting or weakening tests, types, assertions, or thresholds to pass a check.
- Editing `.harness/features.json` status by hand instead of through the gate.
- Committing secrets, or `.harness/trace/` logs.
- Force-pushing, rewriting shared history, or deleting `.git`.
- Weakening CI, gates, budgets, or verification commands.
- Retrying an identical failed action verbatim.
- Claiming success without an observed, recorded result.
- Ending a session with an `in_progress` feature and no handoff.

## Hosts

| Host | Instruction file | Enforcement surface |
| --- | --- | --- |
| Claude Code | `CLAUDE.md` (symlink) | hooks in `.claude/settings.json` |
| Codex | `AGENTS.md` root-to-cwd chain | approval mode; 32 KiB chain cap |
| Antigravity | `AGENTS.md`, `GEMINI.md`, `.agents/rules` | hooks; 24 KB cap; rules need frontmatter |
| dsh | `AGENTS.md` and `CLAUDE.md`, `.agents/skills` | plugin events; 64 KB budget |

## Routing

- Rules: verification, scope, context, safety, sessions, knowledge placement -> `.agents/rules/`
- Procedures: bootstrap, spec-to-features, maker, checker, handoff -> `.agents/skills/`
- Reference: `docs/harness.md`, `docs/runbook.md`, `docs/glossary.md`, `.harness/decisions.md`

## Closeout

1. Update `.harness/progress.md`; move features through the gate, never by hand.
2. Write `.harness/handoff.md` if the feature is not passing.
3. Run `./scripts/closeout.sh` and clear every hard problem.
4. Commit safe work with a message that explains why.
5. Leave a restart path that needs no conversation.