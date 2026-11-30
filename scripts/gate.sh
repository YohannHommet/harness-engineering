#!/usr/bin/env bash
# The hard gate: the only sanctioned way to move feature state.
#
#   ./scripts/gate.sh check                 verify all invariants
#   ./scripts/gate.sh start F-001           mark the single active feature
#   ./scripts/gate.sh pass  F-001 -- ./scripts/verify.sh   run it, then pass
#   ./scripts/gate.sh block F-001 -- reason document a blocker
#   ./scripts/gate.sh verify                run the project's verification command
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

usage() {
  cat <<'USAGE'
Usage: gate.sh <command> [args]

  check                   Validate features.json against the schema and all gate invariants.
  start <id>              Mark a feature in_progress. Fails if another feature is active (WIP=1).
  pass <id> -- <cmd...>   Run the verification command. Record evidence and flip to passing
                          only if it exits 0. The agent never asserts completion by itself.
  block <id> -- <reason>  Record a blocked feature with its reason.
  regress                 Re-run the last passing features; demote any that broke.
  verify                  Run the verification command from .harness/config.json.
  next                    Print the highest-priority ready feature.

Exit codes: 0 ok, 1 violation, 2 usage error.
USAGE
}

cmd_check() {
  python3 "$STATE_PY" check
}

cmd_start() {
  local id="${1:?feature id required}"
  python3 "$STATE_PY" set-status "$id" in_progress
  printf 'Next: implement only %s, then run gate.sh pass %s -- <verification command>\n' "$id" "$id"
}

cmd_pass() {
  local id="${1:?feature id required}"
  shift
  if [ "${1:-}" = "--" ]; then shift; fi
  if [ "$#" -eq 0 ]; then
    bad "gate pass requires the verification command, e.g. gate.sh pass $id -- ./scripts/verify.sh"
    exit 2
  fi
  local command="$*"
  local logdir="$HARNESS_ROOT/.harness/trace"
  mkdir -p "$logdir"
  local logfile="$logdir/verify-$id-$(stamp).log"
  local started
  started="$(now_ms)"

  hdr "Running verification for $id"
  info "$command"
  local code=0
  set +e
  ( cd "$HARNESS_ROOT" && bash -c "$command" ) >"$logfile" 2>&1
  code=$?
  set -e

  if [ "$code" -ne 0 ]; then
    emit_event gate.fail feature="$id" exit="$code" duration_ms="$(( $(now_ms) - started ))" command="$command"
    bad "verification failed (exit $code). Evidence NOT recorded."
    info "log: ${logfile#$HARNESS_ROOT/}"
    printf '\n--- distilled failure (last 20 lines) ---\n'
    tail -n 20 "$logfile"
    printf '\nDo not retry the same approach twice. Distil the error, change something, or block the feature.\n'
    exit 1
  fi

  local commit digestvalue note
  commit="$(repo_commit)"
  digestvalue="$(digest "$logfile")"
  note="captured by gate.sh"
  if [ "$(repo_dirty)" = "dirty" ]; then
    note="$note; working tree was dirty at capture, so this commit is the parent of the verified code"
  elif [ "$(repo_dirty)" = "no-git" ]; then
    note="$note; not a git repository, so the commit field is meaningless"
  fi
  python3 "$STATE_PY" add-evidence "$id" \
    --command "$command" --exit 0 --commit "$commit" --digest "sha256:$digestvalue" \
    --notes "$note"
  python3 "$STATE_PY" set-status "$id" passing --force
  local dirty=false
  [ "$(repo_dirty)" = "dirty" ] && dirty=true
  emit_event gate.pass feature="$id" exit=0 duration_ms="$(( $(now_ms) - started ))" commit="$commit" dirty="$dirty" command="$command"
  ok "$id is passing with recorded evidence (commit $commit, log ${logfile#$HARNESS_ROOT/})"
}

cmd_block() {
  local id="${1:?feature id required}"
  shift
  if [ "${1:-}" = "--" ]; then shift; fi
  local reason="${*:-unspecified}"
  python3 "$STATE_PY" set-status "$id" blocked --note "$reason"
  warn "$id is blocked: $reason"
}

cmd_verify() {
  local command
  command="$(cfg commands.verify)"
  if [ -z "$command" ]; then
    bad "commands.verify is empty in .harness/config.json"
    exit 1
  fi
  bash -c "$command"
}

cmd_regress() {
  local limit="${1:-2}"
  local lines
  lines="$(python3 "$STATE_PY" passing-recent --limit "$limit")"
  if [ -z "$lines" ]; then
    info "no passing features yet: nothing to regress"
    return 0
  fi
  local failed=0
  while IFS="$(printf '\t')" read -r id command; do
    [ -n "$id" ] || continue
    hdr "Regression check: $id"
    info "$command"
    local logdir="$HARNESS_ROOT/.harness/trace"
    mkdir -p "$logdir"
    local logfile="$logdir/regress-$id-$(stamp).log"
    local code=0
    set +e
    ( cd "$HARNESS_ROOT" && bash -c "$command" ) >"$logfile" 2>&1
    code=$?
    set -e
    if [ "$code" -eq 0 ]; then
      emit_event gate.regress_ok feature="$id"
      ok "$id still passes"
    else
      emit_event gate.regress feature="$id" exit="$code" demoted=true
      bad "$id regressed (exit $code). Demoting it so it cannot be trusted."
      tail -n 10 "$logfile" || true
      python3 "$STATE_PY" set-status "$id" not_started --note "regressed at $(date -u +%Y-%m-%dT%H:%M:%SZ); re-verify before retrying" || true
      failed=1
    fi
  done <<< "$lines"
  if [ "$failed" -ne 0 ]; then
    warn "Fix the regression before starting new work: a broken feature is a broken baseline."
    return 1
  fi
  return 0
}

cmd_next() { python3 "$STATE_PY" next; }

case "${1:-}" in
  check)  shift; cmd_check "$@" ;;
  start)  shift; cmd_start "$@" ;;
  pass)   shift; cmd_pass "$@" ;;
  block)  shift; cmd_block "$@" ;;
  regress) shift; cmd_regress "$@" ;;
  verify) shift; cmd_verify "$@" ;;
  next)   shift; cmd_next "$@" ;;
  -h|--help|help|"") usage ;;
  *) bad "unknown gate command: $1"; usage; exit 2 ;;
esac