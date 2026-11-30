#!/usr/bin/env python3
"""Consolidation pass: turn recorded history into proposals, never into edits.

The harness accumulates evidence, events, decisions and failures. This reads them
and writes docs/memory-review.md: rule gaps that repeat, rules that never earn
their place, decisions that point at vanished paths, and metric signals strong
enough to act on.

Nothing is applied automatically. A proposal is reviewed and applied through the
normal gate, so the consolidation loop cannot quietly rewrite its own rules.

    ./scripts/consolidate.py            write docs/memory-review.md and print a summary
    ./scripts/consolidate.py --json     proposals as JSON
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import metrics as metrics_mod

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = os.path.join(ROOT, ".agents", "rules")
DECISIONS = os.path.join(ROOT, ".harness", "decisions.md")
AGENTS = os.path.join(ROOT, "AGENTS.md")
OUT = os.path.join(ROOT, "docs", "memory-review.md")
BACKTICK_PATH = re.compile(r"`([A-Za-z0-9_./-]+)`")
DECISION = re.compile(r"^## (D-[0-9]+): (.+)$")


def read(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def rules():
    found = {}
    if os.path.isdir(RULES):
        for name in sorted(os.listdir(RULES)):
            if name.endswith(".md"):
                found[name] = read(os.path.join(RULES, name))
    return found


def decisions():
    text = read(DECISIONS)
    blocks = re.split(r"^## ", text, flags=re.MULTILINE)
    out = []
    for block in blocks[1:]:
        first, _, body = block.partition("\n")
        match = DECISION.match("## " + first)
        if match:
            out.append({"id": match.group(1), "title": match.group(2).strip(), "body": body})
    return out


def stale_paths(decision):
    missing = []
    for candidate in BACKTICK_PATH.findall(decision["body"]):
        if "/" not in candidate:
            continue
        if not os.path.exists(os.path.join(ROOT, candidate)):
            missing.append(candidate)
    return sorted(set(missing))


def duplicate_lines():
    sources = {}
    files = [AGENTS]
    if os.path.isdir(RULES):
        files += [os.path.join(RULES, name) for name in os.listdir(RULES) if name.endswith(".md")]
    docs = os.path.join(ROOT, "docs")
    if os.path.isdir(docs):
        files += [os.path.join(docs, name) for name in os.listdir(docs)
                  if name.endswith(".md") and name not in ("metrics.md", "memory-review.md")]
    for path in files:
        for line in read(path).splitlines():
            stripped = line.strip()
            if len(stripped) < 45 or stripped.startswith("#") or stripped.startswith("|"):
                continue
            sources.setdefault(stripped, []).append(os.path.relpath(path, ROOT))
    return {line: where for line, where in sources.items() if len(set(where)) >= 2}


def proposals(computed, metas, rules_by_name):
    items = []

    gaps = {}
    for meta in metas:
        if not meta.get("rule_gap"):
            continue
        key = meta.get("rule") or meta.get("subsystem") or "unknown"
        gaps.setdefault(key, []).append(meta)
    for key, occurrences in sorted(gaps.items(), key=lambda item: -len(item[1])):
        if len(occurrences) < 2:
            continue
        target = key if key in rules_by_name else "00-verification.md"
        items.append({
            "kind": "rule_gap",
            "confidence": "high" if len(occurrences) >= 3 else "medium",
            "observation": str(len(occurrences)) + " logged failure(s) attributed to " + key,
            "proposal": "Add one imperative bullet to .agents/rules/" + target +
                        " that makes this failure mechanically visible, or add a check.",
            "action": "edit .agents/rules/" + target + "; then re-run ./scripts/verify.sh",
        })

    cited = {meta.get("rule") for meta in metas if meta.get("rule_gap")}
    if computed["failures"]["logged"] >= 3:
        for name in sorted(rules_by_name):
            if name in cited:
                continue
            items.append({
                "kind": "ablation_candidate",
                "confidence": "low",
                "observation": name + " was never cited in " + str(computed["failures"]["logged"]) + " logged failure(s)",
                "proposal": "Measure it: remove the rule from config.harness.required_rules and run one real task; "
                            "restore it if behaviour degrades.",
                "action": "ablation, not deletion: keep the file until the measurement is recorded in .harness/quality.md",
            })

    for decision in decisions():
        missing = stale_paths(decision)
        if missing:
            items.append({
                "kind": "stale_decision",
                "confidence": "medium",
                "observation": decision["id"] + " points at paths that no longer exist: " + ", ".join(missing[:3]),
                "proposal": "Supersede it with a new decision that records the current paths, and mark the old one superseded.",
                "action": "append a D-xxx entry to .harness/decisions.md",
            })

    for line, where in sorted(duplicate_lines().items())[:5]:
        items.append({
            "kind": "duplicate_knowledge",
            "confidence": "low",
            "observation": "the same sentence appears in " + ", ".join(sorted(set(where))),
            "proposal": "Keep one copy in the narrowest document that applies; delete the others.",
            "action": "edit the two files; no behavioural risk",
        })

    for hint in metrics_mod.hints(computed):
        items.append({
            "kind": "metric_signal",
            "confidence": "medium",
            "observation": hint,
            "proposal": "Act on it with the smallest change: a rule, a gate, or a scope split.",
            "action": "see docs/metrics.md",
        })
    return items


def write_report(items, computed):
    lines = [
        "# Memory review",
        "",
        "Generated by ./scripts/consolidate.py from the event ledger, failure log, decisions and metrics.",
        "Nothing here is applied automatically: review, then act through the normal gate.",
        "",
        "- generated: " + datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "- events considered: " + str(computed["history"]["events"]),
        "- failures tagged: " + str(computed["failures"]["logged"]),
        "- proposals: " + str(len(items)),
        "",
    ]
    if not items:
        lines += ["No proposal: not enough history yet. Keep working and tag failures in the failure log.", ""]
    for index, item in enumerate(items, 1):
        lines += [
            "## " + str(index) + ". " + item["kind"] + " (" + item["confidence"] + " confidence)",
            "",
            "- Observation: " + item["observation"],
            "- Proposal: " + item["proposal"],
            "- Action: " + item["action"],
            "",
        ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(prog="consolidate.py")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    computed = metrics_mod.compute()
    items = proposals(computed, metrics_mod.failure_meta(), rules())

    if args.json:
        print(json.dumps({"metrics": computed, "proposals": items}, indent=2))
        return 0

    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write(write_report(items, computed))
    print("consolidation: " + str(len(items)) + " proposal(s) written to docs/memory-review.md")
    for item in items:
        print("  [" + item["confidence"] + "] " + item["kind"] + ": " + item["observation"][:90])
    return 0


if __name__ == "__main__":
    sys.exit(main())
