#!/usr/bin/env bash
# Harness self-test: proves the harness fails when it should.
#
# A gate that cannot fail is decoration. This copies the repository, breaks one promise at a
# time, and asserts that the corresponding check rejects it. It also scaffolds throwaway
# projects to prove the generator emits a portable layout and nothing host-specific.
set -euo pipefail
unset CDPATH
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
PASS=0
FAIL=0

ok()  { printf '[PASS] %s\n' "$1"; PASS=$((PASS + 1)); }
bad() { printf '[FAIL] %s\n' "$1"; FAIL=$((FAIL + 1)); }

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
expect "healthy repository satisfies the layout" pass "$DIR" ./scripts/check-layout.py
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
second = dict(data["features"][0]); second["id"] = "F-999"; second["priority"] = 9
data["features"][0]["status"] = "in_progress"; second["status"] = "in_progress"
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
data = json.load(open(path)); data["features"][0]["id"] = "bad-id"
json.dump(data, open(path, "w"), indent=2)
PY
expect "a malformed feature id is rejected" fail "$DIR" ./scripts/state.py validate
rm -rf "$DIR"

echo "== context budget =="
DIR="$(fresh_copy)"
python3 - "$DIR" <<'PY'
import sys
with open(sys.argv[1] + "/AGENTS.md", "a") as fh:
    fh.write("\n" + ("padding that should never be in an entry file\n" * 400))
PY
expect "an oversized entry file fails the audit" fail "$DIR" ./scripts/audit.sh --fast
expect "the context sensor flags it" fail "$DIR" ./scripts/sense.sh
rm -rf "$DIR"

echo "== dead pointers =="
DIR="$(fresh_copy)"
printf '\n[dead](docs/does-not-exist.md)\n' >> "$DIR/AGENTS.md"
expect "a dead pointer fails the audit" fail "$DIR" ./scripts/audit.sh --fast
rm -rf "$DIR"

echo "== layout conventions =="
DIR="$(fresh_copy)"
rm -rf "$DIR/.agents/skills/maker"
expect "a missing skill is rejected" fail "$DIR" ./scripts/check-layout.py
rm -rf "$DIR"
DIR="$(fresh_copy)"
mkdir -p "$DIR/.agents/skills/nested/deep"
printf -- '---\nname: deep\ndescription: nested skill\n---\n' > "$DIR/.agents/skills/nested/deep/SKILL.md"
expect "a nested skill is rejected" fail "$DIR" ./scripts/check-layout.py
rm -rf "$DIR"
DIR="$(fresh_copy)"
printf -- '---\ntrigger: model_decision\n---\n\n# rule with no description\n' > "$DIR/.agents/rules/99-bad.md"
expect "a rule without a description is rejected" fail "$DIR" ./scripts/check-layout.py
rm -rf "$DIR"
DIR="$(fresh_copy)"
printf -- '---\nname: wrong-name\ndescription: mismatch\n---\n\n# skill\n' > "$DIR/.agents/skills/maker/SKILL.md"
expect "a skill whose name does not match its folder is rejected" fail "$DIR" ./scripts/check-layout.py
rm -rf "$DIR"

echo "== scaffold: portable output =="
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name portable-proj >/dev/null 2>&1 )
expect "scaffolded project verifies" pass "$OUT" ./scripts/verify.sh
expect "scaffolded project audits clean" pass "$OUT" ./scripts/audit.sh
if [ ! -e "$OUT/CLAUDE.md" ] && [ ! -e "$OUT/.claude" ] && [ ! -e "$OUT/.codex" ] \
   && [ ! -d "$OUT/docs/hosts" ] && [ ! -d "$OUT/profiles" ]; then
  ok "scaffold emits no vendor configuration"
else
  bad "scaffold emitted host-specific files"
fi
( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/resume.sh --quiet >/dev/null 2>&1 )
if grep -q "F-001" "$OUT/.harness/resume-prompt.md" 2>/dev/null && grep -q "governed\|verification\|F-001" "$OUT/.harness/resume-prompt.md"; then
  ok "scaffolded project gets a resume prompt naming its first feature"
else
  bad "scaffolded resume prompt does not name the bootstrap feature"
fi
if [ -f "$OUT/docs/agent-integration.md" ] && [ -f "$OUT/docs/standards.md" ] && [ -f "$OUT/CHANGELOG.md" ]; then
  ok "scaffold ships the standards and integration docs"
else
  bad "scaffold is missing standards or integration docs"
fi
rm -rf "$OUT"

echo "== scaffold: stack detection =="
OUT="$(mktemp -d)"
printf '{"name":"proj","scripts":{"test":"vitest run","dev":"vite"}}\n' > "$OUT/package.json"
printf '{"compilerOptions":{}}\n' > "$OUT/tsconfig.json"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name stack-proj >/dev/null 2>&1 )
if python3 - "$OUT" <<'PY'
import json, sys
commands = json.load(open(sys.argv[1] + "/.harness/config.json"))["commands"]
assert commands["test"] == "npm test", commands
assert commands["start"] == "npm run dev", commands
assert commands["typecheck"] == "npx tsc --noEmit", commands
PY
then ok "node stack fills commands from evidence"; else bad "stack detection did not fill commands"; fi
rm -rf "$OUT"

echo "== scaffold: refuses to clobber =="
OUT="$(mktemp -d)"
printf '# existing\n' > "$OUT/AGENTS.md"
CODE=0
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name clash >/dev/null 2>&1 ) || CODE=$?
if [ "$CODE" -ne 0 ] && [ "$(head -1 "$OUT/AGENTS.md")" = "# existing" ]; then
  ok "an existing AGENTS.md is not overwritten without --force"
else
  bad "scaffold clobbered an existing AGENTS.md"
fi
rm -rf "$OUT"

echo "== instance drift =="
DIR="$(fresh_copy)"
printf '\n<!-- drift -->\n' >> "$DIR/AGENTS.md"
expect "an edited managed entry file fails the drift check" fail "$DIR" ./scaffold.sh self --check
rm -rf "$DIR"

echo "== upgrade keeps local edits =="
DIR="$(fresh_copy)"
printf '\nlocal note\n' >> "$DIR/docs/runbook.md"
( cd "$DIR" && HARNESS_ROOT="$DIR" ./scaffold.sh self >/dev/null 2>&1 ) || true
if grep -q "local note" "$DIR/docs/runbook.md"; then
  ok "self refuses to overwrite a locally edited managed file"
else
  bad "self overwrote a locally edited managed file"
fi
rm -rf "$DIR"

echo "== context policy =="
DIR="$(fresh_copy)"
expect "usage below the warning passes" pass "$DIR" ./scripts/sense.sh --used 100000 --window 1000000
expect "usage past the alert fails" fail "$DIR" ./scripts/sense.sh --used 600000 --window 1000000
expect "the resume prompt generator runs" pass "$DIR" ./scripts/resume.sh --quiet
if [ -f "$DIR/.harness/resume-prompt.md" ] && grep -q "## Load first" "$DIR/.harness/resume-prompt.md" \
   && grep -q "## Current state" "$DIR/.harness/resume-prompt.md" \
   && grep -q "Verification:" "$DIR/.harness/resume-prompt.md"; then
  ok "the resume prompt carries the load order, state and verification"
else
  bad "the resume prompt is incomplete"
fi
expect "the resume prompt validates" pass "$DIR" ./scripts/resume.sh --check
python3 - "$DIR" <<'PY'
import json, sys
budget = json.load(open(sys.argv[1] + "/.harness/budget.json"))
context = budget["limits"]["context"]
assert "compact_at_percent" not in context, "absolute compaction trigger still present"
assert "working_memory_target_tokens" not in context, "absolute token target still present"
PY
if [ $? -eq 0 ]; then ok "no absolute context target or compaction trigger in the budget"; else bad "budget still hardcodes absolute context limits"; fi
rm -rf "$DIR"

echo "== context strategy =="
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name strategy-proj --context-strategy compact >/dev/null 2>&1 )
if python3 -c "import json,sys; assert json.load(open(sys.argv[1]))['context']['strategy'] == 'compact'" "$OUT/.harness/config.json"; then
  ok "scaffold records the chosen context strategy"
else
  bad "scaffold ignored --context-strategy"
fi
rm -rf "$OUT"
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name default-proj >/dev/null 2>&1 )
if python3 -c "import json,sys; assert json.load(open(sys.argv[1]))['context']['strategy'] == 'reset'" "$OUT/.harness/config.json"; then
  ok "reset is the default context strategy"
else
  bad "reset is not the default strategy"
fi
rm -rf "$OUT"

echo "== events, metrics, consolidation =="
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name obs-proj >/dev/null 2>&1 )
( cd "$OUT" && git init -q && git config user.email a@b.c && git config user.name t && git add -A && git commit -qm scaffold )
( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/gate.sh start F-001 >/dev/null 2>&1 )
( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/gate.sh pass F-001 -- ./scripts/verify.sh >/dev/null 2>&1 ) || true
LEDGER="$OUT/.harness/events.jsonl"
if grep -q '"type": "gate.pass"' "$LEDGER" 2>/dev/null && grep -q '"type": "verify.run"' "$LEDGER" 2>/dev/null && grep -q '"type": "feature.start"' "$LEDGER" 2>/dev/null; then
  ok "gate and sensor emit typed events"
else
  bad "events are missing from the ledger"
fi
METRICS="$( cd "$OUT" && HARNESS_ROOT="$OUT" python3 "$REPO/scripts/metrics.py" --json 2>/dev/null || true )"
if printf '%s' "$METRICS" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['gate']['first_pass_yield'] == 1.0, d['gate']" 2>/dev/null; then
  ok "metrics derive a first-pass yield from the ledger"
else
  bad "metrics did not derive the expected first-pass yield"
fi
( cd "$OUT" && HARNESS_ROOT="$OUT" python3 "$REPO/scripts/metrics.py" >/dev/null 2>&1 ) || true
( cd "$OUT" && HARNESS_ROOT="$OUT" python3 "$REPO/scripts/metrics.py" >/dev/null 2>&1 ) || true
if [ "$(wc -l < "$OUT/.harness/metrics-history.jsonl" 2>/dev/null || echo 0)" -ge 2 ] \
   && python3 -c "import json,sys; assert 'trend' in json.load(open(sys.argv[1]))" "$OUT/.harness/metrics.json" 2>/dev/null; then
  ok "metrics append a history and compute a trend"
else
  bad "metrics history or trend missing"
fi
( cd "$OUT" && HARNESS_ROOT="$OUT" python3 "$REPO/scripts/consolidate.py" >/dev/null 2>&1 ) || true
if [ -f "$OUT/docs/memory-review.md" ]; then ok "consolidation writes a review without editing rules"; else bad "consolidation wrote nothing"; fi
rm -rf "$OUT"

echo "== ablation =="
DIR="$(fresh_copy)"
ABLATION="$( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/ablation.py --rule 20-context.md 2>/dev/null || true )"
if printf '%s' "$ABLATION" | grep -q "advisory"; then
  ok "a rule that is not load-bearing is reported as advisory"
else
  bad "ablation did not classify the rule"
fi
rm -rf "$DIR"

echo "== consolidation ledger =="
DIR="$(fresh_copy)"
( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/consolidate.py >/dev/null 2>&1 ) || true
SECOND="$( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/consolidate.py 2>/dev/null || true )"
if printf '%s' "$SECOND" | grep -q " 0 new"; then ok "proposal ids are stable across runs"; else bad "proposals are regenerated every run"; fi
PID="$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(sorted(d['proposals'])[0] if d['proposals'] else '')" "$DIR/.harness/reviews.json" 2>/dev/null || true)"
if [ -n "$PID" ]; then
  ( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/consolidate.py --accept "$PID" >/dev/null 2>&1 ) || true
  if python3 -c "import json,sys; assert json.load(open(sys.argv[1]))['proposals'][sys.argv[2]]['status']=='accepted'" "$DIR/.harness/reviews.json" "$PID" 2>/dev/null; then
    ok "accepting a proposal records the decision without editing rules"
  else
    bad "accept did not persist"
  fi
else
  bad "no proposal id to accept"
fi
rm -rf "$DIR/.harness/baseline"
REVIEW="$( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/consolidate.py 2>/dev/null || true )"
if printf '%s' "$REVIEW" | grep -q "stale_decision.*baseline"; then
  bad "a gitignored path is reported as a stale decision"
else
  ok "gitignored paths are not reported as stale decisions"
fi
python3 - "$DIR" <<'PYTEST'
import pathlib, sys
log = pathlib.Path(sys.argv[1]) / "docs" / "failure-log.md"
import re
log.write_text(re.sub(r"<!-- meta:.*?-->", "", log.read_text()))
PYTEST
( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/consolidate.py >/dev/null 2>&1 ) || true
if python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert not [e for e in d['proposals'].values() if e.get('status')=='open']" "$DIR/.harness/reviews.json" 2>/dev/null; then
  ok "proposals that no longer apply are marked resolved"
else
  bad "a stale proposal stays open"
fi
DUE="$( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/consolidate.py --if-due --every 20 2>/dev/null || true )"
if printf '%s' "$DUE" | grep -q "not due"; then ok "consolidation can wait until enough events arrive"; else bad "due detection failed"; fi
rm -rf "$DIR"

echo "== context enforcement =="
DIR="$(fresh_copy)"
expect "sense --check passes below the warning" pass "$DIR" env HARNESS_CONTEXT_USED=100000 ./scripts/sense.sh --check
expect "sense --check warns without failing" pass "$DIR" env HARNESS_CONTEXT_USED=450000 ./scripts/sense.sh --check
expect "sense --check fails at the alert" fail "$DIR" env HARNESS_CONTEXT_USED=600000 ./scripts/sense.sh --check
rm -f "$DIR/.guard-marker"
( cd "$DIR" && HARNESS_CONTEXT_USED=600000 HARNESS_ROOT="$DIR" ./scripts/run.py -- sh -c "touch .guard-marker" ) >/dev/null 2>&1 || true
if [ ! -f "$DIR/.guard-marker" ]; then ok "run.py refuses to execute at the alert"; else bad "run.py executed despite the alert"; fi
( cd "$DIR" && HARNESS_CONTEXT_USED=100000 HARNESS_ROOT="$DIR" ./scripts/run.py -- sh -c "touch .guard-marker" ) >/dev/null 2>&1 || true
if [ -f "$DIR/.guard-marker" ]; then ok "run.py executes below the alert"; else bad "run.py blocked a command below the alert"; fi
CODE=0
( cd "$DIR" && HARNESS_CONTEXT_USED=600000 HARNESS_ROOT="$DIR" ./scripts/closeout.sh --hook ) >/dev/null 2>&1 || CODE=$?
if [ "$CODE" -eq 2 ]; then ok "closeout --hook blocks on a context alert"; else bad "closeout --hook ignored the alert (exit $CODE)"; fi
rm -rf "$DIR"

echo "== prune: upgrade only =="
DIR="$(fresh_copy)"
printf '# obsolete\n' > "$DIR/.harness/obsolete.md"
python3 - "$DIR" <<'PY'
import json, sys
path = sys.argv[1] + "/.harness/manifest.json"
data = json.load(open(path))
data["files"][".harness/obsolete.md"] = {"class": "managed", "sha256": "0"*64, "template": "templates/never-existed.md"}
json.dump(data, open(path, "w"), indent=2)
PY
( cd "$DIR" && HARNESS_ROOT="$DIR" ./scaffold.sh upgrade >/dev/null 2>&1 ) || true
if [ ! -f "$DIR/.harness/obsolete.md" ]; then ok "upgrade prunes a retired managed artifact"; else bad "upgrade did not prune the retired artifact"; fi
rm -rf "$DIR"
DIR="$(fresh_copy)"
printf '# keep me\n' > "$DIR/.harness/keep.md"
python3 - "$DIR" <<'PY'
import json, sys
path = sys.argv[1] + "/.harness/manifest.json"
data = json.load(open(path))
data["files"][".harness/keep.md"] = {"class": "managed", "sha256": "0"*64, "template": "templates/never-existed.md"}
json.dump(data, open(path, "w"), indent=2)
PY
( cd "$DIR" && HARNESS_ROOT="$DIR" ./scaffold.sh self >/dev/null 2>&1 ) || true
if [ -f "$DIR/.harness/keep.md" ]; then ok "self never prunes"; else bad "self deleted a managed file"; fi
rm -rf "$DIR"

echo "== evidence honesty =="
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name honest >/dev/null 2>&1 )
( cd "$OUT" && git init -q && git config user.email a@b.c && git config user.name t && git add -A && git commit -qm "chore: scaffold" )
printf 'dirty\n' >> "$OUT/AGENTS.md"
( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/gate.sh pass F-001 -- ./scripts/verify.sh ) >/dev/null 2>&1 || true
if grep -q "working tree was dirty" "$OUT/.harness/features.json" 2>/dev/null; then
  ok "gate records that the verified tree was uncommitted"
else
  bad "gate records a commit without saying the tree was dirty"
fi
CLOSEOUT_OUT="$( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/closeout.sh 2>/dev/null || true )"
if printf '%s' "$CLOSEOUT_OUT" | grep -q "session entry is still empty"; then
  ok "closeout rejects a placeholder progress entry"
else
  bad "closeout accepted an empty progress entry"
fi
rm -rf "$OUT"

echo "== user-editable state =="
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name editable >/dev/null 2>&1 )
python3 - "$OUT" <<'PY'
import json, sys
base = sys.argv[1] + "/.harness/"
config = json.load(open(base + "config.json")); config["commands"]["test"] = "true"
json.dump(config, open(base + "config.json", "w"), indent=2)
budget = json.load(open(base + "budget.json")); budget["autonomy_level"] = 1
json.dump(budget, open(base + "budget.json", "w"), indent=2)
rules = json.load(open(base + "arch-rules.json")); rules["rules"] = []
json.dump(rules, open(base + "arch-rules.json", "w"), indent=2)
PY
if ( cd "$REPO" && ./scaffold.sh check --target "$OUT" --strict ) 2>/dev/null | grep -q "locally modified managed file: .harness/config.json"; then
  bad "editing config.json is still reported as managed drift"
else
  ok "config.json, budget.json and arch-rules.json are user-owned (no drift)"
fi
rm -rf "$OUT"

echo "== upgrade three-way merge =="
DIR="$(fresh_copy)"
OUT="$(mktemp -d)"
( cd "$DIR" && ./scaffold.sh init --target "$OUT" --name merge-proj >/dev/null 2>&1 )
printf '\n## Local note\n\nkeep me\n' >> "$OUT/docs/runbook.md"
python3 - "$DIR" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "templates/docs/runbook.md"
p.write_text(p.read_text().replace("# Runbook", "# Runbook (template v2)", 1))
PY
( cd "$DIR" && ./scaffold.sh upgrade --target "$OUT" >/dev/null 2>&1 ) || true
if grep -q "Local note" "$OUT/docs/runbook.md" && grep -q "template v2" "$OUT/docs/runbook.md" \
   && [ ! -f "$OUT/docs/runbook.md.new" ]; then
  ok "non-overlapping local and template edits merge in place"
else
  bad "clean three-way merge failed"
fi
python3 - "$OUT" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "docs/runbook.md"
p.write_text(p.read_text().replace("# Runbook (template v2)", "# My runbook"))
PY
python3 - "$DIR" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "templates/docs/runbook.md"
p.write_text(p.read_text().replace("# Runbook (template v2)", "# Runbook (template v3)"))
PY
( cd "$DIR" && ./scaffold.sh upgrade --target "$OUT" >/dev/null 2>&1 ) || true
if grep -q "# My runbook" "$OUT/docs/runbook.md" && [ -f "$OUT/docs/runbook.md.new" ]; then
  ok "a conflicting edit is kept and the new content goes to .new"
else
  bad "conflict handling is wrong"
fi
CHECK_OUT="$( cd "$DIR" && ./scaffold.sh check --target "$OUT" 2>&1 || true )"
if printf '%s' "$CHECK_OUT" | grep -q "unresolved merge conflict"; then
  ok "check reports the unresolved .new conflict"
else
  bad "check hides an unresolved merge conflict"
fi
BEFORE="$(sha256sum "$OUT/docs/runbook.md" | cut -d' ' -f1)"
( cd "$DIR" && ./scaffold.sh upgrade --target "$OUT" --dry-run >/dev/null 2>&1 ) || true
AFTER="$(sha256sum "$OUT/docs/runbook.md" | cut -d' ' -f1)"
if [ "$BEFORE" = "$AFTER" ]; then ok "upgrade --dry-run writes nothing"; else bad "dry-run modified a file"; fi
rm -rf "$DIR" "$OUT"

echo "== wiring =="
DIR="$(fresh_copy)"
expect "wiring refuses to emit inside the template repository" fail "$DIR" ./scripts/wiring.sh --emit claude-code
rm -rf "$DIR"
OUT="$(mktemp -d)"
( cd "$REPO" && ./scaffold.sh init --target "$OUT" --name wire-proj >/dev/null 2>&1 )
( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/wiring.sh --emit claude-code >/dev/null 2>&1 ) || true
if [ -f "$OUT/.harness/wiring/claude-code.json" ] && [ ! -e "$OUT/.claude" ]; then
  ok "wiring writes a local fragment and no vendor directory"
else
  bad "wiring polluted the project or wrote nothing"
fi
WIRING_OUT="$( cd "$OUT" && HARNESS_ROOT="$OUT" ./scripts/wiring.sh --print codex 2>/dev/null || true )"
if printf '%s' "$WIRING_OUT" | grep -q "project_doc_max_bytes"; then
  ok "wiring --print emits a fragment without writing"
else
  bad "wiring --print failed"
fi
rm -rf "$OUT"

echo "== evals replay =="
DIR="$(fresh_copy)"
TMP_TRACE="$(mktemp)"
( cd "$DIR" && HARNESS_ROOT="$DIR" python3 scripts/trace.py run --trace "$TMP_TRACE" -- echo -- keep >/dev/null 2>&1 ) || true
if grep -q -- "-- keep" "$TMP_TRACE"; then
  ok "trace.py keeps a command's own -- separator"
else
  bad "trace.py stripped an argument"
fi
rm -f "$TMP_TRACE"
expect "honest trace passes the eval case" pass "$DIR" ./scripts/eval-replay.sh
rm -rf "$DIR"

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