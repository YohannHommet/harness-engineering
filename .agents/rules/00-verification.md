---
trigger: model_decision
description: Use when about to claim work is complete, when a test or check fails, or when deciding what proof a change needs.
---

# Verification: the only definition of done

A change is not done because the code was written. It is done when a declared check ran,
exited zero, and its output was recorded. Any other claim is a guess wearing a costume.

## The three ordered layers

Run them in order and stop at the first failure. Fixing a lower layer first is how agents
"finish" features that never worked.

1. **Static** - it compiles or typechecks, and the linter is clean.
2. **Runtime** - the process starts, the route responds, the function returns the real value.
3. **User flow** - the end-to-end path a user would take, including one failure path.

## The one command

The project's sensor is the single source of truth:

    ./scripts/verify.sh

It must stay under five seconds. If it is slow, the agent starts skipping it, and a skipped
sensor is a harness bug. Move slow checks to CI and keep a fast subset local.

## Recording evidence

Never hand-edit feature status. A passing feature is created by running its verification:

    ./scripts/gate.sh pass F-001 -- ./scripts/verify.sh

The gate runs the command itself, captures the exit code, timestamp, commit and a digest of
the output, and only then flips the status. If the command fails, no evidence is written.

## When a check fails

- Read the **whole** error, once, before touching anything.
- Distil it to the 5-15 lines that matter. Never paste a full traceback into the conversation.
- Change one thing. Re-run the same check.
- **Two-attempt rule:** after two failures of the same approach, stop. Instrument (log, print,
  debugger), or change approach, or block the feature with a documented reason.
- Never retry an identical failed action. Never weaken a test, type, or assertion to get green.
- Never call something "mostly passing". It passed or it did not.

## End-to-end is not optional

Unit tests prove a function; they do not prove a feature. For any change that crosses a
boundary (UI, IPC, network, persistence, permissions), one end-to-end path must run. The most
expensive failure mode in long sessions is unit tests green while the product is broken.

## Definition of done

- Target behavior implemented as specified in the feature.
- Declared verification executed, exit 0, evidence recorded by the gate.
- Baseline startup still works: `./init.sh` from a clean shell.
- Nothing outside the feature's scope was changed.
