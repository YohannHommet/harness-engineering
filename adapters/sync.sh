#!/usr/bin/env bash
# Host adapter synchroniser.
#
# Three of the four hosts need nothing but AGENTS.md. Claude Code does not read
# AGENTS.md, so it gets a generated link farm into the canonical corpus. Anything
# generated here is a build artifact: never edit it by hand.
#
#   ./adapters/sync.sh            generate or repair
#   ./adapters/sync.sh --check    exit 1 if a generated artifact has drifted
#   ./adapters/sync.sh --diff     show what drifted
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
MODE="sync"
case "${1:-}" in
  --check) MODE="check" ;;
  --diff)  MODE="diff" ;;
  ""|--sync) MODE="sync" ;;
  *) echo "usage: sync.sh [--check|--diff]" >&2; exit 2 ;;
esac

DRIFT=0
tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT

settings_json() {
  cat <<'JSON'
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/scripts/guard.py\" --host claude",
            "timeout": 15
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "bash -c 'cd \"$CLAUDE_PROJECT_DIR\" && ./scripts/audit.sh --fast >/dev/null || echo \"harness audit is failing: run ./scripts/audit.sh\" >&2'",
            "timeout": 30
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash -c 'cd \"$CLAUDE_PROJECT_DIR\" && ./scripts/closeout.sh --hook'",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
JSON
}

echo "==> adapter sync ($MODE)"
echo "    canonical corpus: AGENTS.md + .agents/"

# 1. CLAUDE.md -> AGENTS.md
check_link() {
  local link="$1" target="$2"
  local wanted
  wanted="$(readlink "$link" 2>/dev/null || echo "")"
  if [ -L "$link" ] && [ "$wanted" = "$target" ]; then
    [ "$MODE" = "check" ] && echo "    ok   $link -> $target"
    return 0
  fi
  DRIFT=1
  if [ "$MODE" = "check" ]; then
    echo "    DRIFT $link (want -> $target, have: ${wanted:-not a symlink})" >&2
    return 0
  fi
  rm -f "$link"
  ln -s "$target" "$link"
  echo "    link $link -> $target"
}

check_link "$ROOT/CLAUDE.md" "AGENTS.md"

# 2. .claude/skills/<name> -> ../../.agents/skills/<name>
mkdir -p "$ROOT/.claude/skills"
for skill in "$ROOT"/.agents/skills/*/; do
  [ -d "$skill" ] || continue
  name="$(basename "$skill")"
  check_link "$ROOT/.claude/skills/$name" "../../.agents/skills/$name"
done
# remove links whose source skill disappeared
for link in "$ROOT"/.claude/skills/*; do
  [ -L "$link" ] || continue
  name="$(basename "$link")"
  if [ ! -d "$ROOT/.agents/skills/$name" ]; then
    DRIFT=1
    if [ "$MODE" = "check" ]; then
      echo "    DRIFT stale skill link .claude/skills/$name" >&2
    else
      rm -f "$link"
      echo "    unlink .claude/skills/$name (skill removed)"
    fi
  fi
done

# 3. .claude/settings.json
settings_json > "$tmpdir/settings.json"
if cmp -s "$tmpdir/settings.json" "$ROOT/.claude/settings.json" 2>/dev/null; then
  [ "$MODE" = "check" ] && echo "    ok   .claude/settings.json"
else
  DRIFT=1
  if [ "$MODE" = "check" ]; then
    echo "    DRIFT .claude/settings.json" >&2
    [ "$MODE" = "diff" ] && diff -u "$ROOT/.claude/settings.json" "$tmpdir/settings.json" || true
  else
    mkdir -p "$ROOT/.claude"
    cp "$tmpdir/settings.json" "$ROOT/.claude/settings.json"
    echo "    write .claude/settings.json"
  fi
fi

# 4. host fragments that are committed sources, not generated output
for fragment in \
  "adapters/codex/config.toml.append" \
  "adapters/antigravity/hooks.json" \
  "adapters/dsh/profile.patch.yaml"; do
  if [ -f "$ROOT/$fragment" ]; then
    [ "$MODE" = "check" ] && echo "    ok   $fragment"
  else
    DRIFT=1
    echo "    MISSING $fragment" >&2
  fi
done

if [ "$MODE" = "check" ] && [ "$DRIFT" -ne 0 ]; then
  echo "==> FAIL: adapters drifted from the canonical corpus; run ./adapters/sync.sh" >&2
  exit 1
fi
if [ "$MODE" = "diff" ] && [ "$DRIFT" -eq 0 ]; then
  echo "    no drift"
fi
echo "==> done"
