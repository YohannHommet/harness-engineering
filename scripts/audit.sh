#!/usr/bin/env bash
# Self-audit: does this repository still satisfy the harness contract?
#
# Harnesses rot like code does. An entry file grows until it is a dumping ground,
# a document gets renamed and the pointer goes dead, a gate is weakened so CI goes
# green. This script is the countermeasure: it checks the harness against its own
# five subsystems and exits non-zero when the harness itself is broken.
#
#   ./scripts/audit.sh          full audit
#   ./scripts/audit.sh --fast   only the checks that must block a commit
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/lib.sh"

FAST=0
[ "${1:-}" = "--fast" ] && FAST=1

CRIT=0
REC=0
has_file() { [ -f "$1" ] && echo 1 || echo 0; }
has_dir()  { [ -d "$1" ] && echo 1 || echo 0; }
is_exec()  { [ -x "$1" ] && echo 1 || echo 0; }
crit() {
  if [ "$3" -eq 1 ]; then ok "$1"; else bad "$1"; [ -n "$2" ] && info "fix: $2"; CRIT=$((CRIT + 1)); fi
}
rec() {
  if [ "$3" -eq 1 ]; then ok "$1"; else warn "$1"; [ -n "$2" ] && info "fix: $2"; REC=$((REC + 1)); fi
}

ENTRY_MAX="$(budget limits.context.entry_file_max_bytes)"
RULE_MAX="$(budget limits.context.rule_file_max_bytes)"
DOC_MAX="$(budget limits.context.doc_file_max_lines)"
ENTRY_MAX="${ENTRY_MAX:-6144}"
RULE_MAX="${RULE_MAX:-10240}"
DOC_MAX="${DOC_MAX:-150}"

printf '%sHarness audit%s\n' "$C_BOLD" "$C_RESET"
printf 'repo: %s\n' "$HARNESS_ROOT"

# ---------------------------------------------------------------- instructions
hdr "1. Instructions"
crit "AGENTS.md exists at the repository root" "create it: it is the only file every host loads" "$(has_file AGENTS.md)"
if [ -f AGENTS.md ]; then
  BYTES="$(file_bytes AGENTS.md)"
  if [ "$BYTES" -le "$ENTRY_MAX" ]; then ok "entry file within budget ($BYTES <= $ENTRY_MAX bytes)"; else bad "entry file is $BYTES bytes (budget $ENTRY_MAX)"; info "move detail into docs/ and leave a pointer"; CRIT=$((CRIT + 1)); fi
  if grep -qE 'scripts/verify\.sh' AGENTS.md; then ok "entry file names the verification command"; else bad "entry file does not name ./scripts/verify.sh"; CRIT=$((CRIT + 1)); fi
  rec "entry file states forbidden moves" "add a short negative-constraint list" "$(grep -qiE 'forbidden|never|must not' AGENTS.md && echo 1 || echo 0)"
  rec "entry file routes to detail documents" "add a routing map with applicability conditions" "$(grep -qE '(\]\(docs/|`docs/)' AGENTS.md && echo 1 || echo 0)"
  rec "entry file points at the agent integration contract" "keep the docs/agent-integration.md pointer in AGENTS.md" "$(grep -qE 'docs/agent-integration.md' AGENTS.md && echo 1 || echo 0)"
  BUDGETOUT="$(python3 scripts/budget.py AGENTS.md 2>&1)" && BUDGETOK=1 || BUDGETOK=0
  crit "entry file within its instruction budget" "trim it: fewer bullets, more pointers" "$BUDGETOK"
  [ "$BUDGETOK" -eq 0 ] && printf '%s\n' "$BUDGETOUT" | sed 's/^/        /'
  DEAD="$(python3 scripts/links.py AGENTS.md || true)"
  if [ -z "$DEAD" ]; then ok "no dead pointers in the entry file"; else bad "entry file points at missing files"; printf '%s\n' "$DEAD" | sed 's/^/        /'; CRIT=$((CRIT + 1)); fi
fi


# ------------------------------------------------------- tools and environment
hdr "2. Tools and environment"
crit "init.sh exists and is executable" "chmod +x init.sh" "$(is_exec init.sh)"
crit "scripts/verify.sh is executable" "chmod +x scripts/verify.sh" "$(is_exec scripts/verify.sh)"
crit "scripts/gate.sh is executable" "chmod +x scripts/gate.sh" "$(is_exec scripts/gate.sh)"
crit "scripts/state.py is executable" "chmod +x scripts/state.py" "$(is_exec scripts/state.py)"
VERIFY_CMD="$(cfg commands.verify)"
if [ -n "$VERIFY_CMD" ]; then ok "config.json records the verification command ($VERIFY_CMD)"; else bad "commands.verify is empty in .harness/config.json"; CRIT=$((CRIT + 1)); fi
rec "runtime version is pinned" "add .tool-versions, .nvmrc or .python-version" "$( [ -f .tool-versions ] || [ -f .nvmrc ] || [ -f .python-version ] && echo 1 || echo 0)"

# ------------------------------------------------------------------------ state
hdr "3. State"
if python3 scripts/state.py validate >/dev/null 2>&1; then ok "features.json validates against features.schema.json"; else bad "features.json is invalid"; python3 scripts/state.py validate 2>&1 | sed 's/^/        /' || true; CRIT=$((CRIT + 1)); fi
GATEOUT="$(python3 scripts/state.py check 2>&1)" && GATEOK=1 || GATEOK=0
crit "gate invariants hold (WIP=1, evidence before passing)" "run ./scripts/gate.sh check" "$GATEOK"
[ "$GATEOK" -eq 0 ] && printf '%s\n' "$GATEOUT" | sed 's/^/        /'
crit "progress.md exists" "create .harness/progress.md" "$(has_file .harness/progress.md)"
rec "progress.md declares a Current Verified State block" "add the block: root, startup, verification, blocker" "$(grep -q 'Current Verified State' .harness/progress.md 2>/dev/null && echo 1 || echo 0)"
rec "progress.md has at least one session entry" "append a Session NNN entry at closeout" "$(grep -qE '^### Session [0-9]+' .harness/progress.md 2>/dev/null && echo 1 || echo 0)"
rec "handoff.md exists" "create .harness/handoff.md" "$(has_file .harness/handoff.md)"
rec "decisions.md exists" "create .harness/decisions.md" "$(has_file .harness/decisions.md)"
rec "evaluator rubric exists" "create .harness/evaluator-rubric.md" "$(has_file .harness/evaluator-rubric.md)"
rec "quality snapshot exists" "create .harness/quality.md" "$(has_file .harness/quality.md)"
LEVEL="$(budget autonomy_level)"
if [ -n "$LEVEL" ] && [ "$LEVEL" -ge 0 ] && [ "$LEVEL" -le 4 ]; then ok "autonomy level is valid (L$LEVEL)"; else bad "budget.json autonomy_level must be 0-4"; CRIT=$((CRIT + 1)); fi

# -------------------------------------------------------------------- feedback
hdr "4. Feedback"
crit "clean-state checklist exists" "create .harness/clean-state-checklist.md" "$(has_file .harness/clean-state-checklist.md)"
if [ -x scaffold.sh ]; then
  crit "template self-test exists" "create tests/harness-selftest.sh" "$(has_file tests/harness-selftest.sh)"
else
  crit "project smoke test exists" "create tests/smoke.sh" "$(has_file tests/smoke.sh)"
fi
rec "tests/ contains at least one test" "add a smoke test the agent can run" "$(ls tests/*.sh >/dev/null 2>&1 && echo 1 || echo 0)"
rec "trace directory exists" "mkdir -p .harness/trace" "$(has_dir .harness/trace)"

# ------------------------------------------------------------------- lifecycle
hdr "5. Lifecycle and hygiene"
if [ -x scripts/check-layout.py ]; then
  if ./scripts/check-layout.py >/dev/null 2>&1; then ok "AGENTS.md + .agents conventions satisfied"; else bad "layout conventions violated"; info "run: ./scripts/check-layout.py"; CRIT=$((CRIT + 1)); fi
else
  bad "scripts/check-layout.py is missing or not executable"; CRIT=$((CRIT + 1))
fi
if [ -x scaffold.sh ] && [ -d templates ]; then
CODE_VERSION="$(grep -oE 'TEMPLATE_VERSION = "[0-9]+\.[0-9]+\.[0-9]+"' lib/scaffold.py 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)"
LOG_VERSION="$(grep -m1 -oE '^## \[[0-9]+\.[0-9]+\.[0-9]+\]' CHANGELOG.md 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)"
if [ -z "$CODE_VERSION" ]; then
  ok "version check skipped (no template library in this project)"
else
  crit "template version matches the latest changelog entry" "align TEMPLATE_VERSION in lib/scaffold.py with CHANGELOG.md" "$( [ -n "$LOG_VERSION" ] && [ "$LOG_VERSION" = "$CODE_VERSION" ] && echo 1 || echo 0 )"
fi
  if ./scaffold.sh self --check >/dev/null 2>&1; then ok "template instance matches the templates (no drift)"; else bad "template instance drifted from templates"; info "run: ./scaffold.sh self"; CRIT=$((CRIT + 1)); fi
else
  info "scaffold.sh not present: this is a derived project, drift check not applicable"
fi
SECRETS="$( { grep -rIlE '(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)' --exclude-dir=.git --exclude-dir=node_modules --exclude=audit.sh --exclude=guard.py . 2>/dev/null || true; } | head -5 )"
if [ -z "$SECRETS" ]; then ok "no obvious committed secrets"; else bad "possible secret material in: $SECRETS"; CRIT=$((CRIT + 1)); fi
rec "trace logs are gitignored" "add .harness/trace/*.log to .gitignore" "$(grep -qE 'trace/.*log' .gitignore 2>/dev/null && echo 1 || echo 0)"

# ---------------------------------------------------------------------- result
hdr "Result"
if [ "$FAST" -eq 1 ]; then
  printf 'critical failures: %s (recommended warnings are suppressed in fast mode)\n' "$CRIT"
else
  printf 'critical failures: %s | recommended warnings: %s\n' "$CRIT" "$REC"
fi
if [ "$CRIT" -gt 0 ]; then
  printf '%sAUDIT FAILED%s\n' "$C_RED" "$C_RESET"
  exit 1
fi
printf '%sAUDIT PASSED%s\n' "$C_GREEN" "$C_RESET"