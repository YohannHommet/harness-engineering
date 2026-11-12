#!/usr/bin/env bash
# Thin entry point: see scripts/resume.py for the generator.
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$HERE/resume.py" "$@"
