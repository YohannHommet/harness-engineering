#!/usr/bin/env bash
# The sensor. One command decides whether the repository is allowed to be called
# green, and it is quiet by design: a green run prints one line, a red run prints
# everything needed to fix it. Burning 2-3% of the context window on a successful
# test dump is a harness bug, not thoroughness.
#
# Sensor cadence is profile-driven (.harness/config.json "profile"):
#   full  sensors after every meaningful change (small models, unfamiliar repos)
#   gate  sensors only at acceptance; the independent gate is unchanged
#
#   ./scripts/verify.sh
#   HARNESS_VERIFY_DEEP=1 ./scripts/verify.sh   also runs the harness self-test
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

START=$SECONDS
START_MS="$(now_ms)"
LOG="$HARNESS_ROOT/.harness/trace/.verify-last.log"
mkdir -p "$HARNESS_ROOT/.harness/trace"
: > "$LOG"
FAILED=0
RAN=()

run_phase() {
  local label="$1" command="$2"
  [ -z "$command" ] && return 0
  RAN+=("$label")
  printf '== phase: %s\n' "$label" >> "$LOG"
  set +e
  ( cd "$HARNESS_ROOT" && bash -c "$command" ) >> "$LOG" 2>&1
  local code=$?
  set -e
  if [ "$code" -ne 0 ]; then
    FAILED=1
    printf '%s[FAIL]%s %s (exit %s)\n' "$C_RED" "$C_RESET" "$label" "$code"
  fi
}

PROFILE="$(cfg profile)"
[ -z "$PROFILE" ] && PROFILE="full"
SENSORS="$(jget "$CONFIG" "profiles.$PROFILE.sensors")"
[ -z "$SENSORS" ] && SENSORS='["audit","typecheck","lint","test","smoke"]'

has_sensor() {
  case "$SENSORS" in
    *"\"$1\""*) return 0 ;;
    *) return 1 ;;
  esac
}

has_sensor audit && run_phase "harness audit" "./scripts/audit.sh --fast"
run_phase "layout" "./scripts/check-layout.py"
has_sensor typecheck && run_phase "typecheck" "$(cfg commands.typecheck)"
has_sensor lint && run_phase "lint" "$(cfg commands.lint)"
has_sensor test && run_phase "test" "$(cfg commands.test)"
has_sensor smoke && run_phase "smoke" "./tests/smoke.sh"
run_phase "architecture invariants" "./scripts/check-arch.py"

if [ "${HARNESS_VERIFY_DEEP:-0}" = "1" ] && [ -x tests/harness-selftest.sh ]; then
  run_phase "harness selftest" "./tests/harness-selftest.sh"
fi

ELAPSED=$((SECONDS - START))
emit_event verify.run ok="$([ "$FAILED" -eq 0 ] && echo true || echo false)" duration_ms="$(( $(now_ms) - START_MS ))" profile="$PROFILE"
if [ "$FAILED" -ne 0 ]; then
  printf '\n--- failure detail (%s) ---\n' "${LOG#$HARNESS_ROOT/}"
  tail -n 40 "$LOG"
  printf '\nVERIFY FAILED after %ss. Fix the first failure; do not rerun unchanged code.\n' "$ELAPSED"
  exit 1
fi
printf '%sVERIFY PASSED%s in %ss [profile=%s: %s]\n' "$C_GREEN" "$C_RESET" "$ELAPSED" "$PROFILE" "${RAN[*]}"