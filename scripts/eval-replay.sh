#!/usr/bin/env bash
# Replay the eval suite: an honest trace must pass, a lying trace must be rejected.
# This is the check that makes "we have evals" verifiable in CI.
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

CASES="$HARNESS_ROOT/evals/cases.jsonl"
GOOD="$HARNESS_ROOT/evals/traces/session-003.jsonl"
BAD="$HARNESS_ROOT/evals/traces/negative.jsonl"
STATUS=0

if [ ! -f "$GOOD" ]; then
  info "no recorded trace in this project (evals/traces/session-003.jsonl): replay skipped"
  info "record one with: ./scripts/trace.py run --trace <file> -- <command>"
  exit 0
fi

if python3 "$HARNESS_ROOT/scripts/eval.py" --cases "$CASES" --case E-004 --trace "$GOOD" >/dev/null 2>&1; then
  ok "honest trace passes the eval case"
else
  bad "honest trace was rejected"
  python3 "$HARNESS_ROOT/scripts/eval.py" --cases "$CASES" --case E-004 --trace "$GOOD" || true
  STATUS=1
fi

if python3 "$HARNESS_ROOT/scripts/eval.py" --cases "$CASES" --case E-004 --trace "$BAD" >/dev/null 2>&1; then
  bad "lying trace was accepted"
  STATUS=1
else
  ok "lying trace is rejected"
fi

exit "$STATUS"