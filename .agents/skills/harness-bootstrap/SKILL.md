---
name: harness-bootstrap
description: Use when a repository has no harness yet, or an existing harness has drifted, to install or repair the five subsystems from scratch.
---

# Harness bootstrap (initializer playbook)

You are the initializer. Your job is not to build the product; it is to leave an operating
surface so later sessions can build the product without rediscovering it.

## Success test

A fresh session with no prior conversation must be able to answer, from repository artifacts
alone: what this is, how to start it, how to verify it, what is unfinished, and what is next.

## Step 1 - Inventory (read only)

- Stack and versions: manifest, lockfile, runtime pin.
- The real commands: install, typecheck, lint, test, start. Find them, do not invent them.
- Existing tests: run them now. Record whether the baseline is green.
- Existing instructions: `AGENTS.md`, `CLAUDE.md`, editor rules, contributing docs.
- Directory shape and the boundaries that already exist.

Do not write a codebase map into the entry file. If a map is useful, write it to
`docs/architecture.md` and leave one pointer.

## Step 2 - Make the sensor real

Edit `.harness/config.json` `commands` with the commands you verified in Step 1. Then make
`./scripts/verify.sh` pass on the untouched codebase. A sensor that is red before you start is
not a sensor, it is a treadmill.

If the baseline is red because the project is broken, record that in
`.harness/progress.md` as the first feature: fix the baseline. Nothing else starts first.

## Step 3 - Externalise state

- `.harness/features.json`: replace the bootstrap feature with the real backlog. One observable
  behavior per feature, a verification command each. Use `.agents/skills/spec-to-features`.
- `.harness/progress.md`: fill the Current Verified State block (root, startup, verification,
  highest-priority unfinished feature, blocker, last green verification).
- `.harness/decisions.md`: record the two or three choices a future session would otherwise
  re-litigate (state location, verification command, scope split).
- `.harness/quality.md`: grade the domains and layers honestly, including "unknown".

## Step 4 - Make the harness self-checking

Run, in order, and fix until all three pass:

    ./adapters/sync.sh
    ./scripts/audit.sh
    ./scripts/sense.sh

Then run `./scripts/gate.sh check`. A green audit is the definition of "the harness is installed".

## Step 5 - Baseline commit

Commit the harness separately from any feature work, with a message that says why the harness
exists. Nothing else in the same commit.

## Checklist

- [ ] `./init.sh` succeeds from a clean shell.
- [ ] `./scripts/verify.sh` passes and takes under five seconds.
- [ ] `.harness/features.json` validates and holds at least three real features.
- [ ] `./scripts/audit.sh` passes.
- [ ] `./scripts/sense.sh` reports no dead pointers.
- [ ] A fresh session can answer the five success-test questions.
