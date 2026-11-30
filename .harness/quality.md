# Quality Snapshot

Grades the codebase, not the session. The evaluator rubric asks "did the agent do good work
this session?"; this document asks "is the project getting stronger or weaker over time?".
Update it after each session that touches more than one area, and always before a benchmark
run or a simplification pass.

Scale: A = strong, B = acceptable, C = fragile, D = broken/unknown.

## Product domains

| Domain | Verification | Agent legibility | Test stability | Key gaps | Grade |
| --- | --- | --- | --- | --- | --- |
| (example) core | B | B | C | no e2e for failure path | B |

## Architectural layers

| Layer | Boundary enforcement | Agent legibility | Grade |
| --- | --- | --- | --- |
| (example) domain | A | B | B |

## Change history

| Date | Change | Grade movement |
| --- | --- | --- |

## Simplification log

Every harness component encodes an assumption about what the model cannot do. Those
assumptions go stale. Once a month: snapshot this file, remove one harness component, run the
verification suite, snapshot again. If grades did not drop, the component was overhead.

| Date | Component removed | Result | Action |
| --- | --- | --- | --- |
| 2026-11-30 | `.agents/rules/50-repository.md` | `check-layout` fails: the rule is listed in `config.harness.required_rules`; `verify` goes red. Behavioural effect unmeasurable without a live session. | Keep. To ablate a rule honestly, remove it from `required_rules` first, then run a multi-session task and compare the failure log. |