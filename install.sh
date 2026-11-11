#!/usr/bin/env bash
# Deprecated: use ./scaffold.sh init --target <dir> --name <name> --stack <id>.
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "install.sh is a shim; delegating to scaffold.sh init" >&2
exec "$HERE/scaffold.sh" init "$@"
