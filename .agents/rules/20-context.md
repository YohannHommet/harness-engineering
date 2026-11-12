---
trigger: model_decision
description: Use when reading files, when output is large or noisy, when the session is getting long, or before delegating exploration.
---

# Context: treat the window as a budget, not a bucket

The context window is working memory. Logic, instruction-following and code precision degrade
as it fills with noise, long before it is full. The budget is in `.harness/budget.json`; the
sensor is `./scripts/sense.sh`.

## Three tiers

- **Hot** - `AGENTS.md`. Loaded every turn, so it stays small and stable. It is a router.
- **Warm** - `.agents/rules/`, `.agents/skills/`, `docs/*.md`. Loaded when the task enters that
  domain, not at startup.
- **Cold** - `docs/design-docs/`, `docs/product-specs/`, `docs/exec-plans/`. Never auto-injected;
  read a targeted range when a decision depends on it.

## Reading rules

- Read a file before editing it. Never edit from memory of a previous session.
- For files over ~150 lines, read a line range around the symbol, not the whole file.
- Search before reading: grep for the identifier, then read the hit's neighborhood.
- Do not re-read a file you already read in this session unless it changed on disk.
- Prefer one precise question to the repository over a broad tour of it.

## Output rules

- Distil command output to the 5-15 lines that decide the next action.
- Truncate build and test logs; never paste more than ~30 lines into the conversation.
- When a tool returns something huge, summarize it immediately and discard the raw text.
- If output is the evidence for a claim, save it to `.harness/trace/` and cite the path.

## Delegation

Cross-cutting exploration (more than ~5 files, recursive search, log archaeology) belongs in a
subagent or a separate session. Give it the question, not the context. Take back only the
answer and `file:line` references. This is a context airlock: the noise stays outside.

## Session boundaries: reset first

The window is large, not infinite. Two thresholds, as a share of the model's window:

- **40%: warning.** Finish the current thought, update state, start planning the exit.
- **55%: alert.** Run `./scripts/resume.sh`, reset the conversation, paste the generated prompt.
  A clean window plus a precise briefing beats a summarized one: compaction preserves the "what"
  and loses the "why", exactly when the "why" is what you need next.

The strategy is a project preference in `.harness/config.json` (`context.strategy`): `reset`
(default) or `compact`. If the project chooses `compact`, preserve the goal, the verified state,
the active failing check and the file being edited; compress history into decisions, never into
vague summaries. Either way the durable record is `.harness/progress.md` and
`.harness/handoff.md`, never the conversation.
