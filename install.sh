#!/usr/bin/env bash
# Deprecated: use ./scaffold.sh init --provider <id> --target <dir>.
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "install.sh is a shim; delegating to scaffold.sh init" >&2
exec "$HERE/scaffold.sh" init --provider "${HARNESS_PROVIDER:-generic}" "$@"
