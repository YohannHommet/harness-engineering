#!/usr/bin/env bash
# Provider-aware harness scaffolder. See lib/scaffold.py for the implementation.
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$HERE/lib/scaffold.py" "$@"
