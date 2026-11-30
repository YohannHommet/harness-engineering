# Case study: notescli

A small Python CLI that stores notes in a JSON file: add, list, done, remove, search, export. It is
deliberately boring — the interesting part is what the harness did around it, not the code.

This is a field note, not a benchmark. It records one project, five features and several sessions,
with the commands used. No comparison against a baseline agent was run.

## Setup

```bash
./scaffold.sh init --target /tmp/dogfood-notes --name notescli --stack python
```

The template was 3.2.0 at scaffold time. The project was upgraded several times as the template gained
the merge (3.4.0), the event ledger and metrics (3.5.0), and the consolidation loop (3.6.x). Every
upgrade was a clean merge; no managed file had been edited, and the seed files (config, features,
architecture) survived untouched.

## Timeline

| Step | What happened | What the harness recorded |
| --- | --- | --- |
| Sessions 1-3 | Three features: add, list, done | Three evidence objects, each with command, exit code, commit and output digest |
| Session 4 | Feature: search | feature.start, verify.run (2.0 s), gate.pass |
| Session 5 | Feature: export | gate.fail on the first attempt, then gate.pass after the fix |
| Context check | Usage simulated at 45% then 60% | warn, alert, resume prompt written |
| Upgrades | 3.2.0 to 3.7.0 over the project's life | upgrade.run events, zero merge conflicts |

## The failing attempt

The export feature was implemented with the checklist mark inverted (done notes printed unchecked).
Two new tests failed. The gate did what it exists to do:

```console
$ ./scripts/gate.sh pass F-005 -- "python3 -m unittest discover -s tests -q"
FAILED (failures=2)
[FAIL] verification failed (exit 1). Evidence NOT recorded.
```

No evidence, feature still open, gate.fail in the ledger. The implementation was fixed and the same
command then passed. This is the only deliberately introduced failure in the project; it exists to
prove that the gate records a refusal as faithfully as a success.

## What the metrics showed

```
features 5/5 | first-pass 0.5 | attempts/feature 1.5 | verify p50 2019 ms
```

- **First-pass yield 0.5** is a direct consequence of the one failing attempt: four features passed
  on their first gate, one did not. The metric measures what it claims to measure.
- **Attempts per feature 1.5** is the same fact from another angle.
- **Verify p50 around 2 s** comes from the project's own suite, not the harness.
- **Regressions: no data.** The project never ran gate.sh regress, so the metric is null rather than
  a misleading zero.

With five features this is an illustration, not a trend.

## What the loop found

Running consolidate.py on the project produced two findings about the template itself:

1. **Duplicate knowledge.** The same paragraph appeared in docs/harness-briefing.md and
   docs/harness.md in every derived project. Fixed at the source in 3.6.2; the manual now points at
   the briefing.
2. **A stale proposal stayed open.** After the first fix, the review counted a proposal whose
   finding no longer existed. Fixed in 3.6.3: proposals that are no longer produced are marked
   resolved.

Both were real defects in shipped content or logic, found by using the thing rather than by reviewing
it again.

## What this does not prove

- It does not show that the harness improves output over an unaided agent: no such comparison was run.
- It does not exercise multi-day work, handoff across many sessions, or real context pressure.
- It does not validate the context thresholds; usage was simulated with the environment variables the
  contract defines.

## Reproduce

```bash
git clone https://github.com/YohannHommet/harness-engineering
cd harness-engineering
./scaffold.sh init --target /tmp/notescli-copy --name notescli --stack python
cd /tmp/notescli-copy
git init -q && git add -A && git commit -qm scaffold
./scripts/gate.sh pass F-001 -- ./scripts/verify.sh
./scripts/metrics.py
./scripts/consolidate.py
```

The project's own record is its .harness directory: evidence in features.json, events in
events.jsonl, the review in docs/memory-review.md.
