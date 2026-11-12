#!/usr/bin/env bash
# Produce local wiring recipes for a runtime, without ever touching the repository.
#
# The template ships no runtime configuration. This helper explains the three
# integration points and, on request, writes a fragment under .harness/wiring/
# (gitignored) that the user copies into their own runtime config.
#
#   ./scripts/wiring.sh                 generic recipe on stdout
#   ./scripts/wiring.sh --list          supported fragments
#   ./scripts/wiring.sh --print <id>    fragment on stdout
#   ./scripts/wiring.sh --emit <id>     write .harness/wiring/<id>.<ext>
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

ARGS_COUNT=$#
MODE="${1:-}"
ID="${2:-}"

case "$MODE" in
  --list) printf 'generic\nclaude-code\ncodex\ndsh\n'; exit 0 ;;
  --print) [ -n "$ID" ] || { bad "--print needs an id"; exit 2; } ;;
  --emit) [ -n "$ID" ] || { bad "--emit needs an id"; exit 2; } ;;
  "") ;;
  *) bad "unknown argument: $MODE"; exit 2 ;;
esac

recipe() {
  cat <<'TXT'
Harness wiring: three integration points, no repository configuration.

1. Pre-execution policy
   Call scripts/guard.py before a tool runs. It reads {tool_name, tool_input} on
   stdin, prints a reason on stderr and exits 2 to block.

2. Completion gate
   Call scripts/closeout.sh --hook when a turn is stopping. Exit 2 means "keep
   working": the message on stderr is the instruction. It blocks three times, then
   lets the session end so a human sees it.

3. Context enforcement
   Export the two integers your runtime knows, then route commands through
   scripts/run.py -- <command>:
     HARNESS_CONTEXT_USED=420000 HARNESS_CONTEXT_WINDOW=1000000
   At the configured alert (55% by default) the command is not executed and the
   message tells you to run scripts/resume.sh and reset.

Nothing above lives in the repository: it is your runtime's job. This is a recipe.
TXT
}

fragment() {
  case "$1" in
    claude-code)
      cat <<'JSON'
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash", "hooks": [ { "type": "command", "command": "python3 scripts/guard.py", "timeout": 15 } ] }
    ],
    "Stop": [
      { "hooks": [ { "type": "command", "command": "./scripts/closeout.sh --hook", "timeout": 30 } ] }
    ]
  }
}
JSON
      ;;
    codex)
      cat <<'TOML'
# Minimal project layer. Codex honours it only once the project is trusted.
project_root_markers = [".git"]
project_doc_max_bytes = 32768
approval_policy = "on-request"
TOML
      ;;
    dsh)
      cat <<'YAML'
# Profile rows. Hooks and subagents are plugins, so the scripts remain the guarantee.
- name: '@deepseek-ai/dsh-agent-instructions'
  config:
    maxBytes: 65536
    instructionFileCandidates: ['AGENTS.md']
- name: '@deepseek-ai/dsh-skill'
  config:
    roots: ['<REPO>/.agents/skills']
YAML
      ;;
    generic) recipe ;;
    *) bad "unknown fragment: $1 (try --list)"; exit 2 ;;
  esac
}

EXT=json
case "$ID" in codex) EXT=toml ;; dsh) EXT=yaml ;; generic) EXT=txt ;; esac

if [ "$ARGS_COUNT" -eq 0 ]; then
  recipe
  exit 0
fi

if [ "$MODE" = "--print" ]; then
  fragment "$ID"
  exit 0
fi

if [ "$MODE" = "--emit" ]; then
  # Emitting writes files: refuse inside the template repository itself.
  if [ -d "$HARNESS_ROOT/templates" ] && [ -f "$HARNESS_ROOT/scaffold.sh" ]; then
    bad "this is the template repository; run --emit from a scaffolded project"
    exit 1
  fi
  mkdir -p .harness/wiring
  fragment "$ID" > ".harness/wiring/$ID.$EXT"
  ok "wrote .harness/wiring/$ID.$EXT (gitignored)"
  info "copy it into your runtime configuration; the repository stays free of it"
  info "the three integration points are in docs/agent-integration.md"
  exit 0
fi