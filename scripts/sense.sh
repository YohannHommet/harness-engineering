#!/usr/bin/env bash
# Context sensor: measures what the harness asks the model to load.
#
# The five-subsystem model makes context a first-class resource, so it must be
# measured like one. Everything here is a budget from .harness/budget.json, not a
# matter of taste.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

ENTRY_MAX="$(budget limits.context.entry_file_max_bytes)"
RULE_MAX="$(budget limits.context.rule_file_max_bytes)"
DOC_MAX="$(budget limits.context.doc_file_max_lines)"

ENTRY_MAX="${ENTRY_MAX:-6144}"
RULE_MAX="${RULE_MAX:-10240}"
DOC_MAX="${DOC_MAX:-150}"


HARD_CAP=24000
EXIT=0
USED_TOKENS=""
WINDOW_OVERRIDE=""
CHECK_ONLY=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --check) CHECK_ONLY=1; shift ;;
    --used) USED_TOKENS="${2:-}"; shift 2 ;;
    --window) WINDOW_OVERRIDE="${2:-}"; shift 2 ;;
    *) shift ;;
  esac
done

STRATEGY="$(jget "$CONFIG" context.strategy)"
WINDOW="$(jget "$CONFIG" context.window_tokens)"
WARN_PCT="$(jget "$CONFIG" context.warning_at_percent)"
ALERT_PCT="$(jget "$CONFIG" context.alert_at_percent)"
STRATEGY="${STRATEGY:-reset}"
WINDOW="${WINDOW:-1000000}"
WARN_PCT="${WARN_PCT:-40}"
ALERT_PCT="${ALERT_PCT:-55}"

if [ "$CHECK_ONLY" -eq 1 ]; then
  # Environment contract: the runtime exports how much of the window is used.
  USED="${HARNESS_CONTEXT_USED:-}"
  WINDOW="${HARNESS_CONTEXT_WINDOW:-$(jget "$CONFIG" context.window_tokens)}"
  WINDOW="${WINDOW:-1000000}"
  WARN_PCT="$(jget "$CONFIG" context.warning_at_percent)"
  ALERT_PCT="$(jget "$CONFIG" context.alert_at_percent)"
  WARN_PCT="${WARN_PCT:-40}"
  ALERT_PCT="${ALERT_PCT:-55}"
  if [ -z "$USED" ]; then
    printf 'context: no HARNESS_CONTEXT_USED exported, advisory only\n'
    exit 0
  fi
  case "$USED" in (*[!0-9]*) printf 'context: HARNESS_CONTEXT_USED must be an integer\n'; exit 2 ;; esac
  PCT=$((USED * 100 / WINDOW))
  printf 'context: %s / %s tokens (%s%%), warn %s%%, alert %s%%\n' "$USED" "$WINDOW" "$PCT" "$WARN_PCT" "$ALERT_PCT"
  if [ "$PCT" -ge "$ALERT_PCT" ]; then
    emit_event context.alert percent="$PCT" used="$USED" window="$WINDOW"
    printf 'context alert: run ./scripts/resume.sh, reset the conversation, paste the prompt\n'
    exit 1
  fi
  if [ "$PCT" -ge "$WARN_PCT" ]; then
    emit_event context.warn percent="$PCT" used="$USED" window="$WINDOW"
    printf 'context warning: finish the thought, update state, prepare the reset\n'
    exit 0
  fi
  emit_event context.ok percent="$PCT" used="$USED" window="$WINDOW"
  exit 0
fi

hdr "Session context policy"
printf 'strategy: %s | window: %s tokens | warn at %s%% | alert at %s%%\n' \
  "$STRATEGY" "$WINDOW" "$WARN_PCT" "$ALERT_PCT"
if [ "$STRATEGY" = "reset" ]; then
  info "on alert: ./scripts/resume.sh, reset the conversation, paste the prompt"
fi

if [ -n "${USED_TOKENS:-}" ]; then
  WINDOW="${WINDOW_OVERRIDE:-$WINDOW}"
  PCT=$((USED_TOKENS * 100 / WINDOW))
  printf 'used: %s / %s tokens (%s%%)\n' "$USED_TOKENS" "$WINDOW" "$PCT"
  if [ "$PCT" -ge "$ALERT_PCT" ]; then
    bad "context alert: run ./scripts/resume.sh, reset, paste the prompt"
    EXIT=1
  elif [ "$PCT" -ge "$WARN_PCT" ]; then
    warn "context warning: finish the thought, update state, prepare the reset"
  else
    ok "context within the working range"
  fi
fi

hdr "Always-loaded budget"

if [ -f AGENTS.md ]; then
  BYTES="$(file_bytes AGENTS.md)"
  TOKENS=$((BYTES / 4))
  PCT=$((BYTES * 100 / ENTRY_MAX))
  printf 'entry file      : %5s bytes (%s tokens), %s%% of budget\n' "$BYTES" "$TOKENS" "$PCT"
  if [ "$BYTES" -gt "$HARD_CAP" ]; then
    bad "entry file exceeds the 24 KB hard cap some hosts truncate at"
    EXIT=1
  elif [ "$BYTES" -gt "$ENTRY_MAX" ]; then
    bad "entry file over budget ($BYTES > $ENTRY_MAX): move detail into docs/ and leave a pointer"
    EXIT=1
  else
    ok "entry file within budget"
  fi
else
  bad "AGENTS.md missing"
  EXIT=1
fi

hdr "Scoped rule files"
if ls .agents/rules/*.md >/dev/null 2>&1; then
  for rule in .agents/rules/*.md; do
    BYTES="$(file_bytes "$rule")"
    if [ "$BYTES" -gt "$HARD_CAP" ]; then
      bad "$rule: $BYTES bytes (over the 24 KB hard cap)"
      EXIT=1
    elif [ "$BYTES" -gt "$RULE_MAX" ]; then
      warn "$rule: $BYTES bytes (over the $RULE_MAX budget)"
    else
      ok "$(basename "$rule"): $BYTES bytes"
    fi
  done
else
  warn "no .agents/rules/*.md found"
fi

hdr "Cold documents"
OVERSIZED=0
if ls docs/*.md >/dev/null 2>&1; then
  for doc in docs/*.md; do
    LINES="$(file_lines "$doc")"
    if [ "$LINES" -gt "$DOC_MAX" ]; then
      warn "$doc: $LINES lines (over $DOC_MAX; split it or trim it)"
      OVERSIZED=$((OVERSIZED + 1))
    fi
  done
  [ "$OVERSIZED" -eq 0 ] && ok "all docs/*.md within $DOC_MAX lines"
fi

hdr "Pointers and duplicates"
DEAD_TOTAL=0
for file in AGENTS.md docs/*.md; do
  [ -f "$file" ] || continue
  DEAD="$(python3 scripts/links.py "$file" || true)"
  if [ -n "$DEAD" ]; then
    while IFS= read -r line; do
      [ -n "$line" ] || continue
      warn "$file -> missing target: $line"
      DEAD_TOTAL=$((DEAD_TOTAL + 1))
    done <<< "$DEAD"
  fi
done
[ "$DEAD_TOTAL" -eq 0 ] && ok "no dead pointers"

ROOT_FILES=$(find . -maxdepth 1 -type f -not -name '.*' | wc -l | tr -d ' ')
if [ "$ROOT_FILES" -gt 12 ]; then
  warn "$ROOT_FILES files at the repository root; consider moving detail into docs/"
else
  ok "$ROOT_FILES files at the repository root"
fi

hdr "Result"
if [ "$EXIT" -ne 0 ]; then
  printf '%sCONTEXT BUDGET VIOLATION%s\n' "$C_RED" "$C_RESET"
  exit 1
fi
printf '%scontext budget healthy%s\n' "$C_GREEN" "$C_RESET"