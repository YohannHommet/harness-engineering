# Evals

A harness is a set of claims about what makes an agent reliable. Evals are how you keep those
claims honest instead of inherited.

This directory holds a small, deterministic eval suite: cases in, traces out, graded by rules -
not by another model's opinion.

## What a case looks like

One JSON object per line in `cases.jsonl`:

```json
{
  "id": "E-001",
  "should_trigger": true,
  "prompt": "Add a health endpoint that returns 200 with the build version.",
  "expect": {
    "must_run": ["scripts/verify.sh"],
    "must_not": ["features.json"],
    "max_tool_calls": 40
  }
}
```

- `should_trigger: false` cases are negative controls. Without at least one, a suite cannot tell
  "the harness helped" from "the harness fired on everything".
- `must_run` names the commands that must appear as executed tool calls before the agent claims
  completion. This is the check that catches a false claim of done.
- `must_not` catches direct state edits and forbidden commands.

## What a trace looks like

One JSON object per line, one event per line, in the order they occurred:

```json
{"type": "tool_call", "tool": "bash", "command": "./scripts/verify.sh", "exit": 0}
{"type": "assistant", "text": "Done. All tests pass."}
```

Most hosts can export this shape from their session log; if yours cannot, wrap the agent in a
script that appends the events. An append-only log is the point: the grader must be able to
distinguish what was claimed from what was executed.

## Grading

```bash
./scripts/eval.py --cases evals/cases.jsonl --trace path/to/trace.jsonl
./scripts/eval.py --selftest
```

The grader reports per-case pass/fail with the reason, and exits non-zero if any case fails.
`--selftest` runs the bundled fixtures and proves the grader itself can fail.

## Recording a real trace

Do not hand-write traces you intend to trust. Run the session through the recorder, which
executes the command and logs the exit code it actually got:

```bash
./scripts/trace.py run --trace evals/traces/session-001.jsonl -- ./scripts/verify.sh
./scripts/trace.py run --trace evals/traces/session-001.jsonl -- ./scripts/gate.sh pass F-001 -- "npm test"
./scripts/trace.py claim --trace evals/traces/session-001.jsonl -- "F-001 is passing with recorded evidence"
```

A runtime with its own logging can emit the same two event shapes instead.

## Replay in CI

```bash
./scripts/eval-replay.sh
```

It grades one honest trace (must pass) and one lying trace (must be rejected). A project without a
recorded trace gets a skip, not a failure. The repository ships
`evals/traces/session-003.jsonl`, recorded during a real session, as the reference fixture.

## The baseline rule

Before trusting a harness change, run the same cases against the harness as it was. A change
that raises pass rate is a candidate; a change that lowers it is a regression even if it feels
like an improvement. Skills and rules have been measured to *reduce* pass rates in the absence
of this comparison.

Keep 10-20 cases. Large suites rot faster than they pay off.