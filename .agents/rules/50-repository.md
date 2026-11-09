---
trigger: model_decision
description: Use when deciding where knowledge belongs, when docs drift from code, or when a fact must survive the session.
---

# The repository is the system of record

An agent has exactly three input channels: the task, the repository contents, and tool output.
Anything that lives only in a chat, a ticket, or someone's head does not exist for the next
session. Knowledge that matters must be written down, close to the code it governs.

## Where knowledge belongs

| Kind of knowledge | Location |
| --- | --- |
| Behavior every session must know | `AGENTS.md` (router, small) |
| A rule for one domain | `.agents/rules/` |
| A repeatable procedure | `.agents/skills/` |
| Module boundaries, data flow, invariants | `docs/architecture.md`, or a local `ARCHITECTURE.md` next to the code |
| Why a decision was made | `.harness/decisions.md` (short) or `docs/design-docs/` (long) |
| What to build and how to know it works | `docs/product-specs/`, then `.harness/features.json` |
| Multi-session plan in flight | `docs/exec-plans/active/`, then `completed/` |
| Current and historical state | `.harness/progress.md` |

## Proximity beats length

A 50-line note next to the code it describes beats a 500-line document far away. If a rule
only applies to one module, put it in that module's `AGENTS.md`, not in the root file.

## Rules must be executable or checkable

A rule that no check can enforce is a suggestion. When possible, pair every rule with a sensor:
a test, a lint rule, a gate invariant, or an audit check. If you cannot check it, say so
explicitly and mark it as judgment.

## Staleness

- Update the document in the same change that invalidates it. A stale document is worse than
  a missing one because the agent trusts it.
- Delete superseded content instead of appending a correction below it.
- `./scripts/sense.sh` reports dead pointers and oversized documents; run it after moving files.
- Never encode in prose what the code already states (types, schemas, configs, commands).

## Fresh-session test

Before ending a session, ask: could a new session with no context answer these five questions
from the repository alone?

1. What does this project do?
2. How do I start it?
3. How do I verify it?
4. What is unfinished right now?
5. What is the next best step?

If any answer requires the conversation, the repository is missing a document.
