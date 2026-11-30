# harness-engineering

A general-purpose repository wired for long-running agent work; the stack is not chosen yet.

Reliability comes from the harness, not the model: the model decides what to write, the harness
decides when it may be called done. The reasoning behind these rules is in
`docs/harness-briefing.md`.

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

## Project rules

- No dead code, commented-out blocks, or placeholder stubs in a commit.
- No change outside the active feature's declared scope.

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

Context is a cost and quality budget, not a correctness limit; anything that must hold belongs in a
gate or hook, not in prose. Read before editing, by line range over ~150 lines; delegate broad
exploration (>5 files) to a subagent and keep only `file:line` answers; distil output to the lines
that decide the next action. At 40% of the window, warn; at 55%, run `./scripts/resume.sh`, reset and paste its prompt.

## Forbidden

- Deleting or weakening tests, types, assertions, or thresholds to pass a check.
- Editing `.harness/features.json` status by hand instead of through the gate.
- Committing secrets, or `.harness/trace/` logs.
- Force-pushing, rewriting shared history, or deleting `.git`.
- Weakening CI, gates, budgets, or verification commands.
- Retrying an identical failed action verbatim.
- Claiming success without an observed, recorded result.
- Ending a session with an `in_progress` feature and no handoff.

## Agent integration

Any agent that reads `AGENTS.md` can work here; any runtime that reads `.agents/skills` finds the procedures.

## Routing

- Rules: verification, scope, context, safety, sessions, repository -> `.agents/rules/`
- Procedures: bootstrap, spec-to-features, maker, checker, handoff -> `.agents/skills/`
- Reference: `docs/harness-briefing.md`, `docs/agent-integration.md`, `docs/standards.md`, `docs/runbook.md`
- Self-improvement: run `./scripts/metrics.py` and `./scripts/consolidate.py`; they write the review documents

## Closeout

1. Update `.harness/progress.md`; move features through the gate, never by hand.
2. Write `.harness/handoff.md` if the feature is not passing.
3. Run `./scripts/closeout.sh` and clear every hard problem.
4. Commit with a Conventional Commit message that explains why.
5. Leave a restart path that needs no conversation.