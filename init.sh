#!/usr/bin/env bash
# Standard startup path. Run this first in every session; it is the only sequence
# the agent is allowed to trust over its own memory.
#
#   ./init.sh                     install, verify, print the start command
#   RUN_START_COMMAND=1 ./init.sh install, verify, then launch the app
#
# Fail-fast and idempotent: it writes no state except through the tools it calls,
# and it stops at the first broken phase instead of stacking work on a bad baseline.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
. scripts/lib.sh

echo "==> [1/6] identity"
echo "    root : $PWD"
echo "    git  : $(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo no-git) @ $(repo_commit) ($(repo_dirty))"

if [ -f .harness/STOP ]; then
  bad "sentinel .harness/STOP is present: halt and ask the human"
  exit 1
fi

echo "==> [2/6] prerequisites"
if command -v python3 >/dev/null 2>&1; then
  info "python3 $(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')"
else
  bad "python3 is required by scripts/state.py, scripts/guard.py and adapters/sync.sh"
  exit 1
fi
python3 scripts/state.py validate >/dev/null
info "feature state is schema-valid"

echo "==> [3/6] dependencies"
INSTALL_CMD="$(cfg commands.install)"
if [ -n "$INSTALL_CMD" ]; then
  info "$INSTALL_CMD"
  bash -c "$INSTALL_CMD"
else
  info "commands.install is empty in .harness/config.json (skip)"
fi

echo "==> [4/6] baseline verification"
VERIFY_CMD="$(cfg commands.verify)"
if [ -n "$VERIFY_CMD" ]; then
  info "$VERIFY_CMD"
  bash -c "$VERIFY_CMD"
else
  bad "commands.verify is empty: the harness has no definition of done"
  exit 1
fi

echo "==> [5/6] state"
python3 scripts/state.py summary | python3 -c 'import json,sys; d=json.load(sys.stdin); print("    features : " + str(d["passing"]) + "/" + str(d["total"]) + " passing"); print("    active   : " + str(d["in_progress"] or "none")); print("    next     : " + str((d["next"] or "none") + " " + (d["next_title"] or "")))'

echo "==> [6/6] start command"
START_CMD="$(cfg commands.start)"
if [ -n "$START_CMD" ]; then
  if [ "${RUN_START_COMMAND:-0}" = "1" ]; then
    echo "    launching: $START_CMD"
    exec bash -c "$START_CMD"
  fi
  info "$START_CMD"
  info "set RUN_START_COMMAND=1 to launch it from init.sh"
else
  info "commands.start is empty (library or service repository)"
fi

echo "==> ready. Read AGENTS.md rules, then ./scripts/status.sh for the next action."
