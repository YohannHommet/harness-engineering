#!/usr/bin/env bash
# One screen a fresh session can read instead of interrogating the repo.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

SUMMARY="$(python3 "$STATE_PY" summary 2>/dev/null || echo '{}')"
PROJECT="$(cfg project)"
LEVEL="$(budget autonomy_level)"
LEVEL_NAME="$(jget "$BUDGET" "levels.$LEVEL.name")"

printf '%s%s%s\n' "$C_BOLD" "${PROJECT:-unknown project}" "$C_RESET"
printf 'branch %s | commit %s | tree %s | autonomy L%s (%s)\n' \
  "$(git -C "$HARNESS_ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo no-git)" \
  "$(repo_commit)" "$(repo_dirty)" "${LEVEL:-?}" "${LEVEL_NAME:-?}"

hdr "State"
printf 'features passing : %s\n' "$(printf '%s' "$SUMMARY" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(str(d.get("passing"))+"/"+str(d.get("total")))' 2>/dev/null || echo '?')"
printf 'active feature   : %s\n' "$(printf '%s' "$SUMMARY" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("in_progress") or "none")' 2>/dev/null || echo '?')"
printf 'next ready       : %s\n' "$(python3 "$STATE_PY" next 2>/dev/null || echo none)"

hdr "Last session"
if [ -f .harness/progress.md ]; then
  LAST="$(grep -nE '^### Session [0-9]+' .harness/progress.md | tail -1 | cut -d: -f1 || true)"
  if [ -n "$LAST" ]; then
    awk -v start="$LAST" 'NR >= start' .harness/progress.md | head -25
  else
    info "no session entries yet"
  fi
fi

hdr "Delivery"
if [ -f .harness/metrics.json ]; then
  python3 - <<'PY'
import json, os
metrics = json.load(open(".harness/metrics.json"))
gate = metrics.get("gate", {})
sensor = metrics.get("sensor", {})
def fmt(value):
    return "n/a" if value is None else str(value)
print("features " + str(metrics["features"]["passing"]) + "/" + str(metrics["features"]["total"]) +
      " | first-pass " + fmt(gate.get("first_pass_yield")) +
      " | attempts/feature " + fmt(gate.get("attempts_per_feature")) +
      " | verify p50 " + fmt(sensor.get("verify_p50_ms")) + " ms")
changes = metrics.get("trend") or {}
if changes:
    print("trend: " + ", ".join(k + " " + ("+" if isinstance(v, (int, float)) and v > 0 else "") + str(v)
                               for k, v in sorted(changes.items())[:4]))
if os.path.exists(".harness/reviews.json"):
    proposals = json.load(open(".harness/reviews.json")).get("proposals", {})
    open_count = sum(1 for entry in proposals.values() if entry.get("status") == "open")
    print("review: " + str(open_count) + " open proposal(s) in docs/memory-review.md")
PY
else
  info "no metrics yet: ./scripts/metrics.py"
fi

hdr "Context"
printf 'strategy : %s (warn %s%%, alert %s%%)\n' \
  "$(jget "$CONFIG" context.strategy)" "$(jget "$CONFIG" context.warning_at_percent)" "$(jget "$CONFIG" context.alert_at_percent)"
if [ -f .harness/resume-prompt.md ]; then
  info "resume prompt ready: .harness/resume-prompt.md"
else
  info "no resume prompt yet: ./scripts/resume.sh generates one"
fi

hdr "Blockers and sentinel"
if [ -f .harness/STOP ]; then
  bad "sentinel .harness/STOP is present: halt and escalate to the human"
else
  ok "no stop sentinel"
fi
if python3 "$STATE_PY" check >/dev/null 2>&1; then
  ok "gate invariants hold"
else
  bad "gate invariants violated: run ./scripts/gate.sh check"
fi

hdr "Next action"
printf '1. Read AGENTS.md if you have not loaded it yet.\n'
printf '2. Run ./scripts/status.sh (this screen) and ./scripts/gate.sh check.\n'
printf '3. Run ./init.sh, then ./scripts/verify.sh to confirm the baseline is green.\n'
printf '4. Take the next ready feature above, or resume the active one.\n'
printf '5. Near the context alert? ./scripts/resume.sh, then reset and paste.\n'