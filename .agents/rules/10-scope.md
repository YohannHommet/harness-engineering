---
trigger: model_decision
description: Use when choosing what to work on, when tempted to fix something unrelated, or when a task feels too large to finish.
---

# Scope: one feature at a time

Scope discipline is a context-budget decision, not a style preference. A session with
context C split across k parallel tasks gives each task C/k. Below a threshold, none of them
finish, and a half-finished feature is worse than an untouched one.

## Invariants

- **WIP=1.** Exactly one feature may be `in_progress`. The gate enforces it.
- **Pick by priority, not by interest.** `./scripts/gate.sh next` returns the highest-priority
  feature whose dependencies are passing. Take it.
- **Declare the scope before starting.** The feature's `scope` list is the set of paths you may
  touch. If the work needs a file outside it, update the scope first and say why.
- **Finish or block.** A session ends with the feature passing, or with a documented blocker,
  or with a handoff. It does not end "mostly done".

## The four-field task packet

Before editing, write these four lines. If you cannot, the task is not ready:

1. **Goal** - the behavior that will exist afterwards.
2. **Verification** - the exact command that proves it.
3. **Files** - the paths you expect to touch.
4. **Must not change** - the invariants, interfaces, or unrelated behavior that stay fixed.

The fourth field is the one agents skip and the one that prevents most regressions.

## Overreach signals

Stop and re-scope if you notice any of these:

- Editing more than ~3 files that the feature did not name.
- "While I am here" refactors, renames, or formatting sweeps.
- Adding an abstraction for a second use case that does not exist yet.
- Changing the verification command, the gate, or the budget to make the work pass.
- Writing code for a feature that is not the active one.

## Under-finish signals

- Code written, no verification run.
- Verification run once, never after the last edit.
- A feature marked passing while a known path is broken.
- Notes that say "should work" or "not tested".

## When the feature is too big

Split it. A feature is too big if its verification cannot be described as one command or one
observable user action. Create the smaller features in `.harness/features.json`, keep the
current one active, and let the next session take the rest.
