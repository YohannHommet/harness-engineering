#!/usr/bin/env python3
"""Loop controller for autonomy level 3 (maker-checker).

A loop is only a loop if it can stop. This controller owns the stop conditions so
neither the maker nor the checker can talk itself into continuing: rounds,
no-progress detection, the blocker flag and the human sentinel are all external
state, not model judgment.

    ./scripts/loop.py next                      print the next round packet
    ./scripts/loop.py record --result fail --note "tests still red"
    ./scripts/loop.py status
    ./scripts/loop.py reset

Exit codes for 'record': 0 continue, 10 success, 11 rounds exhausted,
12 no progress, 13 blocked, 14 sentinel present.
"""
import argparse
import datetime
import json
import os
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, ".harness", "loop-state.json")
FEATURES = os.path.join(ROOT, ".harness", "features.json")
BUDGET = os.path.join(ROOT, ".harness", "budget.json")


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_state(state):
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
        fh.write("\n")


def blank_state(budget):
    limits = budget.get("limits", {})
    return {
        "feature": None,
        "round": 0,
        "max_rounds": limits.get("max_turns_per_feature", 20),
        "max_no_progress_rounds": limits.get("max_no_progress_rounds", 3),
        "no_progress": 0,
        "last_signature": "",
        "status": "idle",
        "history": [],
    }


def feature_by_id(features, feature_id):
    for feature in features.get("features", []):
        if feature["id"] == feature_id:
            return feature
    return None


def cmd_status(_args):
    state = load(STATE, {}) or {}
    if not state:
        print("idle: no loop state; run loop.py next")
        return 0
    print(
        "feature=%s round=%s/%s no_progress=%s/%s status=%s"
        % (
            state.get("feature"),
            state.get("round"),
            state.get("max_rounds"),
            state.get("no_progress"),
            state.get("max_no_progress_rounds"),
            state.get("status"),
        )
    )
    return 0


def cmd_next(_args):
    budget = load(BUDGET, {}) or {}
    features = load(FEATURES, {}) or {}
    state = load(STATE) or blank_state(budget)

    if os.path.exists(os.path.join(ROOT, ".harness", "STOP")):
        print("STOP sentinel present: halt and escalate to the human")
        return 14

    active = [f for f in features.get("features", []) if f["status"] == "in_progress"]
    if active:
        feature = active[0]
    else:
        ready = [f for f in features.get("features", []) if f["status"] == "not_started"]
        ready.sort(key=lambda f: f["priority"])
        if not ready:
            print("no ready feature: nothing to loop on")
            return 10
        feature = ready[0]

    if state.get("feature") != feature["id"]:
        state = blank_state(budget)
        state["feature"] = feature["id"]
        state["status"] = "running"
    save_state(state)

    print("ROUND %s/%s  FEATURE %s  %s" % (state["round"] + 1, state["max_rounds"], feature["id"], feature["title"]))
    print()
    print("MAKER CONTRACT  -> .agents/skills/maker/SKILL.md")
    print("SCOPE LOCK      -> " + (", ".join(feature.get("scope", [])) or "(declare a scope before starting)"))
    print("VERIFICATION    -> " + "; ".join(feature["verification"]))
    print("EVIDENCE GATE   -> ./scripts/gate.sh pass " + feature["id"] + " -- " + feature["verification"][0])
    print()
    print("CHECKER CONTRACT -> .agents/skills/checker/SKILL.md (fresh context, must not see maker reasoning)")
    print()
    print("After the checker returns, record the round:")
    print('  ./scripts/loop.py record --result pass|fail --note "<one line>"')
    return 0


def cmd_record(args):
    budget = load(BUDGET, {}) or {}
    state = load(STATE) or blank_state(budget)
    features = load(FEATURES, {}) or {}
    feature = feature_by_id(features, state.get("feature")) if state.get("feature") else None

    state["round"] = state.get("round", 0) + 1
    signature = (args.note or "").strip()
    if args.result == "fail":
        if signature and signature == state.get("last_signature"):
            state["no_progress"] = state.get("no_progress", 0) + 1
        else:
            state["no_progress"] = 1
    else:
        state["no_progress"] = 0
    state["last_signature"] = signature
    state["history"].append(
        {
            "round": state["round"],
            "result": args.result,
            "note": args.note,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        }
    )

    exit_code = 0
    reason = "continue"
    if os.path.exists(os.path.join(ROOT, ".harness", "STOP")):
        exit_code, reason = 14, "sentinel present"
    elif feature and feature["status"] == "passing":
        exit_code, reason = 10, "feature passing"
    elif feature and feature["status"] == "blocked":
        exit_code, reason = 13, "feature blocked"
    elif state["round"] >= state["max_rounds"]:
        exit_code, reason = 11, "rounds exhausted"
    elif state["no_progress"] >= state["max_no_progress_rounds"]:
        exit_code, reason = 12, "no progress for %s rounds" % state["no_progress"]

    state["status"] = "stopped" if exit_code else "running"
    save_state(state)
    print("round %s recorded (%s) -> %s" % (state["round"], args.result, reason))

    if exit_code == 12:
        print("Do not start round %s. Distil the failure, change the approach, or ask the human." % (state["round"] + 1))
    if exit_code == 11:
        print("Budget exhausted. Hand off with .harness/handoff.md and stop.")
    return exit_code


def cmd_reset(_args):
    budget = load(BUDGET, {}) or {}
    save_state(blank_state(budget))
    print("loop state reset")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Maker-checker loop controller")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status").set_defaults(func=cmd_status)
    sub.add_parser("next").set_defaults(func=cmd_next)
    record = sub.add_parser("record")
    record.add_argument("--result", choices=["pass", "fail", "partial"], required=True)
    record.add_argument("--note", default="")
    record.set_defaults(func=cmd_record)
    sub.add_parser("reset").set_defaults(func=cmd_reset)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())