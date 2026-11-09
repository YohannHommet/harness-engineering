---
trigger: model_decision
description: Use at session start, before ending a session, when resuming after a break, or when handing work to another agent.
---

# Sessions: startup, closeout, handoff

Long work is a relay, not a marathon. Each session must leave the next one able to continue
without a conversation, a narrator, or a guess.

## Startup (every session, in order)

1. Confirm the working directory and the repository root.
2. Read `AGENTS.md` if it is not already loaded.
3. Run `./scripts/status.sh` - one screen of state, no guessing.
4. Read the last entry in `.harness/progress.md`.
5. Run `./init.sh`, then `./scripts/verify.sh`.
6. If the baseline is red, fix the baseline first. Never stack a feature on a broken start.
7. Take the next ready feature with `./scripts/gate.sh next`, or resume the active one.

## Closeout (every session, in order)

1. Record what actually happened in `.harness/progress.md` (including failures).
2. Leave feature state truthful: at most one `in_progress`, no false `passing`.
3. If the feature is not passing, write `.harness/handoff.md`.
4. Run `./scripts/closeout.sh` and clear every hard problem it reports.
5. Commit safe work with a message that explains why, not what.
6. Confirm `./init.sh` would succeed for the next session.

## Handoff contract

`.harness/handoff.md` is a transfer document, not a transcript. It carries: verified state,
changes made, what is broken or unverified, the next best step, the exact commands, and the
scope lock ("what must not change during that step"). Reference files by path; never paste
code or diffs.

## Commits

- One logical change per commit.
- The message says why the change exists and what was verified.
- Never commit a state where `./scripts/verify.sh` fails.
- Never commit secrets, generated noise, or `.harness/trace/` logs.
- Do not mix harness changes with feature changes: the harness is infrastructure.

## Decisions

A decision that a future session could re-litigate belongs in `.harness/decisions.md`:
decision, why, rejected alternative and why it was rejected, and the constraint it creates.
Without the rejected alternative, future sessions retry it.
