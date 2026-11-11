#!/usr/bin/env bash
# Harness self-test: proves the harness actually fails when it should.
#
# A gate that cannot fail is decoration. This script copies the repository to a
# temporary directory, breaks one promise at a time, and asserts that the
# corresponding check rejects it.
set -euo pipefail
# A caller-exported CDPATH makes 'cd' echo the resolved path and corrupts
# command substitution; clear it before any root discovery.
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
PASS=0
FAIL=0

ok()   { printf '[PASS] %s\n' "$1"; PASS=$((PASS + 1)); }
bad()  { printf '[FAIL] %s\n' "$1"; FAIL=$((FAIL + 1)); }

fresh_copy() {
  local dir
  dir="$(mktemp -d)"
  ( cd "$REPO" && tar --exclude=.git --exclude=.harness/loop-state.json -cf - . ) | ( cd "$dir" && tar -xf - )
  printf '%s' "$dir"
}

expect() {
  local label="$1" want="$2" dir="$3"; shift 3
  local code=0
  ( cd "$dir" && HARNESS_ROOT="$dir" "$@" ) >/dev/null 2>&1 || code=$?
  if [ "$want" = "fail" ] && [ "$code" -ne 0 ]; then ok "$label"; return 0; fi
  if [ "$want" = "pass" ] && [ "$code" -eq 0 ]; then ok "$label"; return 0; fi
  bad "$label (exit $code, wanted $want)"
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "== baseline =="
DIR="$(fresh_copy)"
expect "healthy repository passes the audit" pass "$DIR" ./scripts/audit.sh
expect "healthy repository passes the gate" pass "$DIR" ./scripts/gate.sh check
expect "provider contract holds" pass "$DIR" ./scripts/check-provider.py
rm -rf "$DIR"

echo "== gate: evidence is mandatory =="
DIR="$(fresh_copy)"
python3 - "$DIR" <<'PY'
import json, sys
path = sys.argv[1] + "/.harness/features.json"
data = json.load(open(path))
data["features"][0]["status"] = "passing"
data["features"][0]["evidence"] = []
json.dump(data, open(path, "w"), indent=2)
PY
expect "passing without evidence is rejected" fail "$DIR" ./scripts/gate.sh check
expect "the audit also rejects it" fail "$DIR" ./scripts/audit.sh
rm -rf "$DIR"

echo "== gate: WIP=1 =="
DIR="$(fresh_copy)"
python3 - "$DIR" <<'PY'
import json, sys
path = sys.argv[1] + "/.harness/features.json"
data = json.load(open(path))
second = dict(data["features"][0])
second["id"] = "F-002"
second["title"] = "second"
second["priority"] = 2
data["features"][0]["status"] = "in_progress"
second["status"] = "in_progress"
data["features"].append(second)
json.dump(data, open(path, "w"), indent=2)
PY
expect "two active features are rejected" fail "$DIR" ./scripts/gate.sh check
rm -rf "$DIR"

echo "== gate: schema =="
DIR="$(fresh_copy)"
python3 - "$DIR" <<'PY'
import json, sys
path = sys.argv[1] + "/.harness/features.json"
data = json.load(open(path))
data["features"][0]["id"] = "bad-id"
json.dump(data, open(path, "w"), indent=2)
PY
expect "a malformed feature id is rejected" fail "$DIR" ./scripts/state.py validate
rm -rf "$DIR"

echo "== entry file budget =="
DIR="$(fresh_copy)"
python3 - "$DIR" <<'PY'
import sys
path = sys.argv[1] + "/AGENTS.md"
with open(path, "a") as fh:
    fh.write("\n" + ("padding line that should never be in an entry file\n" * 400))
PY
expect "an oversized entry file fails the audit" fail "$DIR" ./scripts/audit.sh --fast
expect "the context sensor flags it" fail "$DIR" ./scripts/sense.sh
rm -rf "$DIR"

echo "== dead pointers =="
DIR="$(fresh_copy)"
printf '\n[dead](docs/does-not-exist.md)\n' >> "$DIR/AGENTS.md"
expect "a dead pointer fails the audit" fail "$DIR" ./scripts/audit.sh --fast
rm -rf "$DIR"

echo "== provider contract =="
DIR="$(fresh_copy)"
printf '# stray tool-specific file\n' > "$DIR/CLAUDE.md"
expect "a competing CLAUDE.md is rejected" fail "$DIR" ./scripts/check-provider.py
rm -rf "$DIR"
DIR="$(fresh_copy)"
rm -rf "$DIR/.agents/skills/maker"
expect "a missing skill is rejected" fail "$DIR" ./scripts/check-provider.py
rm -rf "$DIR"
DIR="$(fresh_copy)"
mkdir -p "$DIR/.agents/skills/nested/deep"
printf -- '---\nname: deep\ndescription: nested\n---\n' > "$DIR/.agents/skills/nested/deep/SKILL.md"
expect "a nested skill is rejected (hosts do not discover it)" fail "$DIR" ./scripts/check-provider.py
rm -rf "$DIR"

echo "== provider matrix =="
for PROVIDER in generic codex agy dsh all; do
  OUT="$(mktemp -d)"
  ( cd "$REPO" && ./scaffold.sh init --provider "$PROVIDER" --target "$OUT" --name matrix-proj >/dev/null 2>&1 )
  if ( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/check-provider.py >/dev/null 2>&1 ); then
    ok "$PROVIDER: scaffold passes its own provider contract"
  else
    bad "$PROVIDER: scaffold failed its provider contract"
  fi
  case "$PROVIDER" in
    agy)
      [ -f "$OUT/.agents/hooks.json" ] && [ ! -e "$OUT/.codex" ] && [ ! -e "$OUT/CLAUDE.md" ] \
        && ok "agy: emits .agents/hooks.json, omits .codex and CLAUDE.md" \
        || bad "agy: wrong file set"
      ;;
    codex)
      [ -f "$OUT/.codex/config.toml" ] && [ -f "$OUT/.codex/agents/maker.toml" ] && [ ! -e "$OUT/.agents/hooks.json" ] \
        && ok "codex: emits .codex config and agent TOML, omits agy hooks" \
        || bad "codex: wrong file set"
      ;;
    dsh)
      [ -f "$OUT/.harness/dsh-profile.patch.yaml" ] && [ ! -e "$OUT/.codex" ] \
        && ok "dsh: emits the profile patch only" \
        || bad "dsh: wrong file set"
      ;;
    all)
      [ -f "$OUT/.codex/agents/maker.toml" ] && [ -f "$OUT/.agents/hooks.json" ] && [ -f "$OUT/.harness/dsh-profile.patch.yaml" ] \
        && ok "all: emits every disjoint provider artifact" \
        || bad "all: missing a provider artifact"
      ;;
  esac
  rm -rf "$OUT"
done

echo "== provider switch =="
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --provider codex --target "$OUT" --name switch-proj >/dev/null 2>&1 )
( cd "$REPO" && ./scaffold.sh switch --provider agy --target "$OUT" >/dev/null 2>&1 )
if [ ! -e "$OUT/.codex" ] && [ -f "$OUT/.agents/hooks.json" ]; then
  ok "switching provider removes the previous provider's artifacts"
else
  bad "switching provider left orphans"
fi
rm -rf "$OUT"

echo "== guard =="
DIR="$(fresh_copy)"
expect "rm -rf / is denied" fail "$DIR" ./scripts/guard.py --command "rm -rf /"
expect "a normal command is allowed" pass "$DIR" ./scripts/guard.py --command "ls -la"
expect "force-push to main is denied" fail "$DIR" ./scripts/guard.py --command "git push --force origin main"
rm -rf "$DIR"

echo "== loop stop conditions =="
DIR="$(fresh_copy)"
( cd "$DIR" && HARNESS_ROOT="$DIR" ./scripts/loop.py reset >/dev/null )
for _ in 1 2; do ( cd "$DIR" && HARNESS_ROOT="$DIR" ./scripts/loop.py record --result fail --note "same error" >/dev/null 2>&1 ) || true; done
CODE=0
( cd "$DIR" && HARNESS_ROOT="$DIR" ./scripts/loop.py record --result fail --note "same error" >/dev/null 2>&1 ) || CODE=$?
if [ "$CODE" -eq 12 ]; then ok "the loop stops after 3 no-progress rounds (exit 12)"; else bad "loop did not stop (exit $CODE)"; fi
mkdir -p "$DIR/.harness" && : > "$DIR/.harness/STOP"
CODE=0
( cd "$DIR" && HARNESS_ROOT="$DIR" ./scripts/loop.py next >/dev/null 2>&1 ) || CODE=$?
if [ "$CODE" -eq 14 ]; then ok "the sentinel halts the loop (exit 14)"; else bad "sentinel ignored (exit $CODE)"; fi
rm -rf "$DIR"

echo
printf 'selftest: %s passed, %s failed\n' "$PASS" "$FAIL"
if [ "$FAIL" -ne 0 ]; then exit 1; fi
echo "HARNESS SELFTEST PASSED"