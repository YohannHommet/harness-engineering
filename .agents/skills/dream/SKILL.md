---
name: dream
description: Use periodically or when the consolidation pass reports proposals, to review memory, accept or reject proposals, and apply one as a gated feature.
---

# Dream (consolidation pass)

The harness records events, failures and decisions. This procedure turns that history
into decisions instead of impressions. It changes nothing by itself.

## When to run

- Every ~20 new events, or once a week, whichever comes first.
- Before starting a new epic: the review often shows which rule is missing.
- When `./scripts/status.sh` shows open proposals older than the current milestone.

## Procedure

1. Refresh the numbers: `./scripts/metrics.py`. Read `docs/metrics.md`, especially the
   "What to do next" section and the trend since the last run.
2. Run the pass: `./scripts/consolidate.py`. It writes `docs/memory-review.md` and updates
   `.harness/reviews.json`.
3. Read the review. Each proposal has a stable id, an observation and a concrete action.
4. Decide, one at a time:
   - `./scripts/consolidate.py --reject <id>` when the proposal is noise or premature.
   - `./scripts/consolidate.py --accept <id>` when the change is right.
5. An accepted proposal is not applied yet. Turn it into a feature
   (`.agents/skills/spec-to-features`) with a verification command, then gate it normally.
6. When the change lands, record it in `.harness/progress.md` and, if it changes the harness,
   in `.harness/decisions.md`.

## Rules

- Never edit a rule or a decision to make a proposal disappear. Accept it, apply it, or reject it
  with a reason.
- One proposal per feature. Bundling them defeats the point of the review.
- A rule that has never been cited in a failure is a candidate for **measurement**, not deletion:
  record the ablation in `.harness/quality.md`.
- If the same proposal keeps reappearing after being accepted, the application was incomplete:
  check that the verification actually covers it.
