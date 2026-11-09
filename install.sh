#!/usr/bin/env bash
# Thin installer: copy this harness into a project repository.
#
#   ./install.sh --target ../my-project --name "my-project"
#   ./install.sh                       install into the current directory
#
# Refuses to overwrite an existing AGENTS.md unless --force is given, because two
# competing instruction files are worse than none.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="$PWD"
NAME=""
FORCE=0
WITH_CI=1
SKIP_VERIFY=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --name) NAME="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --no-ci) WITH_CI=0; shift ;;
    --skip-verify) SKIP_VERIFY=1; shift ;;
    -h|--help)
      sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

mkdir -p "$TARGET"
TARGET="$(cd "$TARGET" && pwd)"
NAME="${NAME:-$(basename "$TARGET")}"

echo "==> installing harness"
echo "    from: $SRC"
echo "    to  : $TARGET ($NAME)"

if [ -f "$TARGET/AGENTS.md" ] && [ "$FORCE" -ne 1 ]; then
  echo "!! $TARGET/AGENTS.md already exists. Refusing to create a second constitution." >&2
  echo "   Re-run with --force to overwrite, or merge by hand." >&2
  exit 1
fi

for item in AGENTS.md .agents .harness adapters scripts tests docs init.sh .editorconfig .gitignore; do
  if [ -e "$SRC/$item" ]; then
    rm -rf "${TARGET:?}/$item"
    cp -a "$SRC/$item" "$TARGET/$item"
  fi
done

if [ "$WITH_CI" -eq 1 ] && [ -f "$SRC/.github/workflows/harness.yml" ]; then
  mkdir -p "$TARGET/.github/workflows"
  cp -a "$SRC/.github/workflows/harness.yml" "$TARGET/.github/workflows/harness.yml"
fi

# runtime state must never be copied from the template
rm -f "$TARGET/.harness/loop-state.json" "$TARGET/.harness/STOP"
find "$TARGET/.harness/trace" -type f ! -name '.gitkeep' -delete 2>/dev/null || true

# personalise
python3 - "$TARGET" "$NAME" <<'PY'
import json, os, sys
target, name = sys.argv[1], sys.argv[2]
for rel in (".harness/config.json", ".harness/features.json"):
    path = os.path.join(target, rel)
    if not os.path.exists(path):
        continue
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    data["project"] = name
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
print("    personalised project name: " + name)
PY

chmod +x "$TARGET/init.sh" "$TARGET"/scripts/*.sh "$TARGET"/scripts/*.py "$TARGET/adapters/sync.sh" "$TARGET"/tests/*.sh 2>/dev/null || true
ln -sfn AGENTS.md "$TARGET/CLAUDE.md"

( cd "$TARGET" && ./adapters/sync.sh >/dev/null ) && echo "    adapters generated"

if [ "$SKIP_VERIFY" -eq 0 ]; then
  echo "==> verifying the installed harness"
  ( cd "$TARGET" && ./scripts/verify.sh ) || {
    echo "!! verification failed in the target repository" >&2
    echo "   Fix .harness/config.json commands, then re-run ./scripts/verify.sh" >&2
    exit 1
  }
fi

cat <<NEXT

==> installed. Next steps:

  1. Edit .harness/config.json
       commands.install / typecheck / lint / test / start
  2. Write your first features:  .agents/skills/spec-to-features/SKILL.md
       then ./scripts/gate.sh start F-001
  3. Fill .harness/progress.md "Current Verified State"
  4. Keep the harness honest:  ./scripts/verify.sh && ./scripts/audit.sh
  5. Commit the harness before starting feature work.

NEXT
