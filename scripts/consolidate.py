#!/usr/bin/env python3
"""Consolidation pass: turn recorded history into tracked proposals, never edits.

The harness accumulates evidence, events, decisions and failures. This reads them
and maintains docs/memory-review.md plus a proposal ledger:

    .harness/reviews.json   stable proposal ids, first/last seen, accept/reject

Proposals are stable across runs (id = hash of kind + observation + proposal), so a
review can be accepted or rejected once and stay decided. Applying a proposal is
still a normal gated change: this script never edits a rule (D-016).

    ./scripts/consolidate.py                    full pass, write the review
    ./scripts/consolidate.py --if-due           only when enough new events arrived
    ./scripts/consolidate.py --accept <id>      record acceptance
    ./scripts/consolidate.py --reject <id>      record rejection
    ./scripts/consolidate.py --json             proposals and ledger as JSON
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import metrics as metrics_mod

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = os.path.join(ROOT, ".agents", "rules")
DECISIONS = os.path.join(ROOT, ".harness", "decisions.md")
AGENTS = os.path.join(ROOT, "AGENTS.md")
OUT = os.path.join(ROOT, "docs", "memory-review.md")
LEDGER = os.path.join(ROOT, ".harness", "reviews.json")
BACKTICK_PATH = re.compile(r"`([A-Za-z0-9_./-]+)`")
DECISION = re.compile(r"^## (D-[0-9]+): (.+)$")
DUE_EVERY_EVENTS = 20
# Paths that are local by design: absent in a clone, never a stale pointer.
LOCAL_PREFIXES = (".harness/baseline", ".harness/trace", ".harness/wiring",
                  ".harness/loop-state.json", ".harness/resume-prompt.md")


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def is_local_only(candidate):
    if candidate.startswith(LOCAL_PREFIXES):
        return True
    try:
        result = subprocess.run(["git", "check-ignore", "-q", candidate], cwd=ROOT,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except OSError:
        return False


def stale_paths(decision):
    missing = []
    for candidate in BACKTICK_PATH.findall(decision["body"]):
        if "/" not in candidate or is_local_only(candidate):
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
    items.sort(key=lambda item: (item["kind"], item["observation"]))
    return items


def proposal_id(item):
    key = item["kind"] + "|" + item["observation"] + "|" + item["proposal"]
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]


def load_ledger():
    try:
        with open(LEDGER, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        data.setdefault("proposals", {})
        data.setdefault("last_run", {"ts": None, "events": 0})
        return data
    except (OSError, json.JSONDecodeError):
        return {"schema": 1, "proposals": {}, "last_run": {"ts": None, "events": 0}}


def save_ledger(ledger):
    os.makedirs(os.path.dirname(LEDGER) or ".", exist_ok=True)
    with open(LEDGER, "w", encoding="utf-8") as handle:
        json.dump(ledger, handle, indent=2, sort_keys=True)
        handle.write("\n")


def sync(items, computed, ledger):
    stamp = now()
    known = ledger["proposals"]
    new_ids = []
    for item in items:
        pid = proposal_id(item)
        item["id"] = pid
        existing = known.get(pid)
        if existing is None:
            known[pid] = {
                "kind": item["kind"], "confidence": item["confidence"],
                "observation": item["observation"], "proposal": item["proposal"],
                "action": item["action"], "first_seen": stamp, "last_seen": stamp,
                "status": "open",
            }
            new_ids.append(pid)
        else:
            existing.update({"confidence": item["confidence"], "observation": item["observation"],
                             "proposal": item["proposal"], "action": item["action"],
                             "last_seen": stamp})
            if existing.get("status") not in ("accepted", "rejected"):
                existing["status"] = "open"
        item["status"] = known[pid]["status"]
        item["is_new"] = pid in new_ids
    current = {item["id"] for item in items}
    for pid, entry in known.items():
        if pid not in current and entry.get("status") == "open":
            entry["status"] = "resolved"
            entry["resolved_at"] = stamp
    ledger["last_run"] = {"ts": stamp, "events": computed["history"]["events"]}
    save_ledger(ledger)
    return ledger, new_ids


def write_report(items, computed, ledger, new_ids):
    accepted = [entry for entry in ledger["proposals"].values() if entry.get("status") == "accepted"]
    rejected = [entry for entry in ledger["proposals"].values() if entry.get("status") == "rejected"]
    open_items = [item for item in items if item["status"] == "open"]
    lines = [
        "# Memory review",
        "",
        "Generated by ./scripts/consolidate.py from the event ledger, failure log, decisions and metrics.",
        "Nothing here is applied automatically: accept or reject a proposal, then act through the normal gate.",
        "",
        "- generated: " + now(),
        "- events considered: " + str(computed["history"]["events"]),
        "- failures tagged: " + str(computed["failures"]["logged"]),
        "- proposals: " + str(len(items)) + " (" + str(len(new_ids)) + " new, " + str(len(open_items)) + " open)",
        "- accepted: " + str(len(accepted)) + " | rejected: " + str(len(rejected)),
        "",
    ]
    if not items:
        lines += ["No proposal: not enough history yet. Keep working and tag failures in the failure log.", ""]
    if new_ids:
        lines += ["## New this run", ""]
        for item in items:
            if item["is_new"]:
                lines += ["### " + item["id"] + " - " + item["kind"] + " (" + item["confidence"] + ")", "",
                          "- Observation: " + item["observation"],
                          "- Proposal: " + item["proposal"],
                          "- Action: " + item["action"], ""]
    others = [item for item in items if not item["is_new"] and item["status"] == "open"]
    if others:
        lines += ["## Still open", ""]
        for item in others:
            lines += ["### " + item["id"] + " - " + item["kind"] + " (" + item["confidence"] + ")", "",
                      "- Observation: " + item["observation"],
                      "- Proposal: " + item["proposal"],
                      "- Action: " + item["action"], ""]
    if accepted or rejected:
        lines += ["## Decided", ""]
        for entry in sorted(accepted, key=lambda e: e["first_seen"]):
            lines.append("- accepted " + entry["kind"] + ": " + entry["observation"][:100])
        for entry in sorted(rejected, key=lambda e: e["first_seen"]):
            lines.append("- rejected " + entry["kind"] + ": " + entry["observation"][:100])
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(prog="consolidate.py")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--if-due", action="store_true")
    parser.add_argument("--every", type=int, default=DUE_EVERY_EVENTS)
    parser.add_argument("--accept", default="")
    parser.add_argument("--reject", default="")
    args = parser.parse_args()

    ledger = load_ledger()

    if args.accept or args.reject:
        target = args.accept or args.reject
        entry = ledger["proposals"].get(target)
        if entry is None:
            sys.exit("unknown proposal id: " + target)
        entry["status"] = "accepted" if args.accept else "rejected"
        entry["decided_at"] = now()
        save_ledger(ledger)
        print("proposal " + target + " -> " + entry["status"] + ". Applying it remains a gated change.")
        return 0

    computed = metrics_mod.compute()

    if args.if_due:
        seen = ledger["last_run"].get("events", 0)
        if computed["history"]["events"] - seen < args.every:
            print("consolidation: not due (" + str(computed["history"]["events"] - seen) +
                  " new event(s), threshold " + str(args.every) + ")")
            return 0

    items = proposals(computed, metrics_mod.failure_meta(), rules())
    ledger, new_ids = sync(items, computed, ledger)

    if args.json:
        print(json.dumps({"metrics": computed, "proposals": items, "ledger": ledger}, indent=2))
        return 0

    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write(write_report(items, computed, ledger, new_ids))
    print("consolidation: " + str(len(items)) + " proposal(s), " + str(len(new_ids)) +
          " new, written to docs/memory-review.md")
    for item in items:
        if item["is_new"]:
            print("  [" + item["confidence"] + "] " + item["id"] + " " + item["kind"] + ": " + item["observation"][:80])
    return 0


if __name__ == "__main__":
    sys.exit(main())