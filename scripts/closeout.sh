#!/usr/bin/env bash
# Closeout sensor: called at the end of a session (Stop hook, or by hand).
#
# A session may not end with a false claim of completion, unrecorded work, or a
# dirty tree that hides half-finished state.
#
#   ./scripts/closeout.sh            advisory: print what is left
#   ./scripts/closeout.sh --strict   exit 1 if the session cannot be closed cleanly
#   ./scripts/closeout.sh --hook     host Stop-hook mode: exit 2 to keep the agent working
#
# The Stop hook is the only place a host actually enforces a definition of done, so
# it is worth wiring. It also needs a re-entrancy guard: an agent that cannot satisfy
# the hook will otherwise loop. Three blocks, then let the session end so a human sees it.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

STRICT=0
HOOK=0
case "${1:-}" in
  --strict) STRICT=1 ;;
  --hook)   HOOK=1 ;;
esac
PROBLEMS=0

hdr "Closeout check"

if python3 "$STATE_PY" check >/dev/null 2>&1; then
  ok "feature state is consistent"
else
  bad "feature state violates the gate: run ./scripts/gate.sh check"
  PROBLEMS=$((PROBLEMS + 1))
fi

ACTIVE="$(python3 "$STATE_PY" summary 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("in_progress") or "")' 2>/dev/null || true)"
if [ -n "$ACTIVE" ]; then
  warn "$ACTIVE is still in_progress"
  if [ -f .harness/handoff.md ]; then
    ok "handoff.md exists for the next session"
  else
    bad "no .harness/handoff.md: the next session will have to guess"
    PROBLEMS=$((PROBLEMS + 1))
  fi
else
  ok "no feature left in_progress"
fi

if [ -f .harness/progress.md ]; then
  TODAY="$(date +%Y-%m-%d)"
  LAST_BLOCK="$(awk '/^### Session/{buf=""} {buf = buf $0 "\n"} END{printf "%s", buf}' .harness/progress.md)"
  FILLED=0
  printf '%s' "$LAST_BLOCK" | grep -qE '^-[[:space:]]*(Completed|Verification run):[[:space:]]*\S' && FILLED=1
  if [ "$FILLED" -eq 1 ] && grep -q "$TODAY" .harness/progress.md; then
    ok "progress.md has a filled session entry from today"
  elif [ "$FILLED" -eq 1 ]; then
    warn "progress.md has a filled entry, but not from today"
  else
    warn "progress.md session entry is still empty; fill Completed and Verification run"
  fi
fi

if [ "$(repo_dirty)" = "dirty" ]; then
  warn "working tree is dirty: commit safe work or document why it is uncommitted"
else
  ok "working tree is clean"
fi

if [ -f .harness/clean-state-checklist.md ]; then
  ok "clean-state checklist available for the human review"
fi

if [ -n "${HARNESS_CONTEXT_USED:-}" ] && [ -x scripts/sense.sh ]; then
  if ! ./scripts/sense.sh --check >/dev/null 2>&1; then
    bad "context alert: run ./scripts/resume.sh, reset, paste the prompt"
    PROBLEMS=$((PROBLEMS + 1))
  else
    ok "context within the working range"
  fi
fi

STRATEGY="$(jget "$CONFIG" context.strategy)"
if [ -n "$ACTIVE" ] && [ "$STRATEGY" = "reset" ] && [ -x scripts/resume.sh ]; then
  if ./scripts/resume.sh --quiet >/dev/null 2>&1; then
    ok "resume prompt regenerated: .harness/resume-prompt.md"
  else
    warn "could not regenerate the resume prompt"
  fi
fi

hdr "Result"
COUNTER="$HARNESS_ROOT/.harness/trace/.stop-blocks"
emit_event session.end problems="$PROBLEMS" active="${ACTIVE:-}" strategy="${STRATEGY:-}"
if [ -x scripts/consolidate.py ] && [ -f .harness/events.jsonl ]; then
  CONSOLIDATE_OUT="$(./scripts/consolidate.py --if-due 2>/dev/null || true)"
  case "$CONSOLIDATE_OUT" in
    ""|*"not due"*) ;;
    *) info "$CONSOLIDATE_OUT" ;;
  esac
fi
if [ "$PROBLEMS" -gt 0 ]; then
  if [ "$HOOK" -eq 1 ]; then
    mkdir -p "$(dirname "$COUNTER")"
    BLOCKS="$(cat "$COUNTER" 2>/dev/null || echo 0)"
    if [ "$BLOCKS" -ge 3 ]; then
      rm -f "$COUNTER"
      printf 'closeout: %s problem(s) remain after 3 blocks; ending the session so a human sees them.\n' "$PROBLEMS" >&2
      exit 0
    fi
    printf '%s\n' "$((BLOCKS + 1))" > "$COUNTER"
    printf 'closeout blocked: %s hard problem(s). Run ./scripts/gate.sh check, then ./scripts/closeout.sh for detail.\n' "$PROBLEMS" >&2
    exit 2
  fi
  if [ "$STRICT" -eq 1 ]; then
    printf '%sCLOSEOUT BLOCKED%s\n' "$C_RED" "$C_RESET"
    exit 1
  fi
fi
rm -f "$COUNTER"
printf 'closeout check complete (%s hard problems)\n' "$PROBLEMS"