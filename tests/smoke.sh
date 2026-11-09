#!/usr/bin/env bash
# Minimal smoke test. Replace it with something that proves the product boots.
# It must stay fast and deterministic; the agent runs it many times per session.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/../scripts/lib.sh"

hdr "Smoke"
if [ -f AGENTS.md ]; then ok "entry file present"; else bad "entry file missing"; exit 1; fi
if python3 scripts/state.py validate >/dev/null 2>&1; then ok "feature state valid"; else bad "feature state invalid"; exit 1; fi
info "replace tests/smoke.sh with a real boot check for this project"
