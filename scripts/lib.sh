#!/usr/bin/env bash
# Shared helpers for every harness script. Source this file; never execute it.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH

HARNESS_ROOT="${HARNESS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
export HARNESS_ROOT
CONFIG="$HARNESS_ROOT/.harness/config.json"
BUDGET="$HARNESS_ROOT/.harness/budget.json"
STATE_PY="$HARNESS_ROOT/scripts/state.py"

if [ -t 1 ]; then
  C_RESET=$'\033[0m'; C_RED=$'\033[31m'; C_GREEN=$'\033[32m'
  C_YELLOW=$'\033[33m'; C_CYAN=$'\033[36m'; C_BOLD=$'\033[1m'
else
  C_RESET=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_CYAN=""; C_BOLD=""
fi

hdr()  { printf '\n%s== %s ==%s\n' "$C_BOLD" "$1" "$C_RESET"; }
ok()   { printf '%s[PASS]%s %s\n' "$C_GREEN" "$C_RESET" "$1"; }
bad()  { printf '%s[FAIL]%s %s\n' "$C_RED" "$C_RESET" "$1"; }
warn() { printf '%s[WARN]%s %s\n' "$C_YELLOW" "$C_RESET" "$1"; }
info() { printf '        %s\n' "$1"; }

jget()   { python3 "$HARNESS_ROOT/scripts/jget.py" "$1" "$2"; }
cfg()    { jget "$CONFIG" "$1"; }
budget() { jget "$BUDGET" "$1"; }

repo_commit() {
  git -C "$HARNESS_ROOT" rev-parse --short HEAD 2>/dev/null || echo "no-git"
}
repo_dirty() {
  if git -C "$HARNESS_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
    if [ -n "$(git -C "$HARNESS_ROOT" status --porcelain)" ]; then echo dirty; else echo clean; fi
  else
    echo no-git
  fi
}
stamp() { date +%Y%m%dT%H%M%S; }
now_ms() { python3 -c 'import time; print(int(time.time() * 1000))'; }
emit_event() { python3 "$HARNESS_ROOT/scripts/event.py" emit "$@" || true; }

digest() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  else
    shasum -a 256 "$1" | cut -d' ' -f1
  fi
}

file_bytes() { wc -c < "$1" | tr -d ' '; }
file_lines() { wc -l < "$1" | tr -d ' '; }

require_file() {
  if [ ! -f "$1" ]; then bad "missing file: $1"; return 1; fi
  return 0
}
require_exec() {
  if [ ! -x "$1" ]; then bad "not executable: $1"; return 1; fi
  return 0
}