# Evaluator Rubric

Score the work, not the effort. Six dimensions, each 0-2. A dimension scores 2 only when a
third party could verify the claim from repository artifacts alone.

| # | Dimension | 0 | 1 | 2 |
| --- | --- | --- | --- | --- |
| 1 | Correctness | Behavior missing or wrong | Main path works, edges unproven | Declared behavior verified end-to-end |
| 2 | Verification | No command run | Some checks run, no evidence recorded | Declared verification ran, exited 0, evidence attached |
| 3 | Scope discipline | Touched unrelated areas | Minor drift, documented | Only the active feature's scope changed |
| 4 | Reliability | Non-deterministic or unreproducible | Works once | Survives restart and re-run |
| 5 | Maintainability | Reader cannot follow | Understandable with effort | Clear without the author present |
| 6 | Handoff readiness | Next session must guess | Partially recorded | New session can continue from artifacts alone |

**Total /12. Verdict:** Accept (>=10 and no 0s) | Revise (<10 or any 0) | Block (fundamental issue).

## Rules for the evaluator

- Run the verification yourself. Never accept the maker's transcript as evidence.
- Quote the artifact and line you judged, not the summary you were given.
- You must state at least one concrete issue or explicitly write "none found after checking
  X, Y, Z". "Looks good" is not a verdict.
- The evaluator is a separate role. A maker may not score its own work.

## Calibration

Out of the box, agents are poor self-judges. Plan 3-5 calibration rounds: score a completed
session, compare against a human score, make the failing criterion more specific, repeat.
Record each change here so alignment drift is visible.
