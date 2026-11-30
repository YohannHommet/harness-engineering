#!/usr/bin/env python3
"""Single authority over .harness/features.json.

Why this file exists: a plain JSON file is writable by any agent, so prose rules
about "one feature at a time" and "evidence before passing" are unenforceable.
Every structural promise the harness makes about feature state is enforced here,
and every other script delegates to it.

Dependency-free on purpose: only the Python standard library. The checked-in
features.schema.json is the contract, and this file validates against that same
schema file, so the contract and the enforcer cannot drift apart.
"""
import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import eventlib
except ImportError:  # pragma: no cover - scripts ship together
    eventlib = None

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEATURES = os.path.join(ROOT, ".harness", "features.json")
SCHEMA = os.path.join(ROOT, ".harness", "features.schema.json")

PY_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def json_type_name(value):
    if isinstance(value, bool):
        return "boolean"
    return {
        dict: "object",
        list: "array",
        str: "string",
        int: "integer",
        float: "number",
        type(None): "null",
    }.get(type(value), type(value).__name__)


def validate(instance, schema, path="$", errors=None):
    """Validate the draft-07 subset this harness actually uses.

    Deliberately not a full implementation: it covers type, const, enum,
    required, properties, additionalProperties, items, minItems, minLength,
    minimum and pattern. Unknown keywords are ignored, which keeps the schema
    forward-compatible without silently weakening the checks below.
    """
    if errors is None:
        errors = []

    expected = schema.get("type")
    if expected:
        allowed = PY_TYPES[expected]
        ok = isinstance(instance, allowed)
        if expected in ("integer", "number") and isinstance(instance, bool):
            ok = False
        if not ok:
            errors.append(path + ": expected " + expected + ", got " + json_type_name(instance))
            return errors

    if "const" in schema and instance != schema["const"]:
        errors.append(path + ": expected const " + json.dumps(schema["const"]) + ", got " + json.dumps(instance))

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(path + ": " + json.dumps(instance) + " is not one of " + json.dumps(schema["enum"]))

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(path + ": missing required property '" + key + "'")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                validate(value, props[key], path + "." + key, errors)
            elif schema.get("additionalProperties") is False:
                errors.append(path + ": unexpected property '" + key + "'")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(path + ": expected at least " + str(schema["minItems"]) + " items, got " + str(len(instance)))
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, value in enumerate(instance):
                validate(value, item_schema, path + "[" + str(index) + "]", errors)

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(path + ": expected at least " + str(schema["minLength"]) + " characters")
        if "pattern" in schema and not __import__("re").search(schema["pattern"], instance):
            errors.append(path + ": " + json.dumps(instance) + " does not match " + schema["pattern"])

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(path + ": expected >= " + str(schema["minimum"]) + ", got " + str(instance))

    return errors


def read_state():
    if not os.path.exists(FEATURES):
        sys.exit("E000: missing " + FEATURES)
    data = load(FEATURES)
    errors = validate(data, load(SCHEMA))
    if errors:
        print("E001: features.json violates features.schema.json", file=sys.stderr)
        for error in errors:
            print("  - " + error, file=sys.stderr)
        sys.exit(1)
    return data


def find(data, feature_id):
    for feature in data["features"]:
        if feature["id"] == feature_id:
            return feature
    sys.exit("E002: unknown feature id " + feature_id)


def next_feature(data):
    active = [f for f in data["features"] if f["status"] == "in_progress"]
    if active:
        return active[0]
    passing = {f["id"] for f in data["features"] if f["status"] == "passing"}
    ready = [
        f
        for f in data["features"]
        if f["status"] in ("not_started", "blocked")
        and all(dep in passing for dep in f.get("depends_on", []))
    ]
    ready.sort(key=lambda f: f["priority"])
    return ready[0] if ready else None


def gate_errors(data, budget):
    """Everything that must be true before a session may claim progress."""
    errors = []
    features = data["features"]
    active = [f for f in features if f["status"] == "in_progress"]

    if len(active) > 1:
        errors.append("E010: " + str(len(active)) + " features are in_progress (max 1): " + ", ".join(f["id"] for f in active))

    if data["rules"].get("passing_requires_evidence", True):
        for feature in features:
            if feature["status"] != "passing":
                continue
            if not feature["evidence"]:
                errors.append("E011: " + feature["id"] + " is passing with no evidence")
                continue
            if not any(item["exit"] == 0 for item in feature["evidence"]):
                errors.append("E012: " + feature["id"] + " is passing but no evidence records exit 0")
            if not any(item.get("command") for item in feature["evidence"]):
                errors.append("E013: " + feature["id"] + " is passing with an evidence object missing its command")

    ids = [f["id"] for f in features]
    if len(ids) != len(set(ids)):
        errors.append("E014: duplicate feature ids")

    for feature in features:
        if feature["status"] == "blocked" and not feature.get("notes", "").strip():
            errors.append("E015: " + feature["id"] + " is blocked without a documented reason in notes")
        if feature["status"] == "in_progress" and not feature.get("verification"):
            errors.append("E016: " + feature["id"] + " is in_progress with no verification steps")

    passing = {f["id"] for f in features if f["status"] == "passing"}
    for feature in features:
        if feature["status"] == "in_progress":
            for dep in feature.get("depends_on", []):
                if dep not in passing:
                    errors.append("E017: " + feature["id"] + " is in_progress but dependency " + dep + " is not passing")

    if budget:
        max_active = budget.get("limits", {}).get("max_active_features", 1)
        if len(active) > max_active:
            errors.append("E018: " + str(len(active)) + " active features exceeds budget.json max_active_features=" + str(max_active))

    if not features:
        errors.append("E019: no features declared; run .agents/skills/spec-to-features")

    return errors


def cmd_validate(_args):
    data = read_state()
    print("OK: " + str(len(data["features"])) + " features, schema valid")
    return 0


def cmd_check(args):
    data = read_state()
    budget = None
    budget_path = os.path.join(ROOT, ".harness", "budget.json")
    if os.path.exists(budget_path):
        budget = load(budget_path)
    errors = gate_errors(data, budget)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors}))
    else:
        for error in errors:
            print(error, file=sys.stderr)
        if not errors:
            print("OK: gate invariants hold")
    return 1 if errors else 0


def cmd_next(args):
    data = read_state()
    feature = next_feature(data)
    if feature is None:
        print("NONE")
        return 0
    if args.json:
        print(json.dumps(feature))
    else:
        print(feature["id"] + " | " + feature["title"] + " | status=" + feature["status"] + " | verify: " + "; ".join(feature["verification"]))
    return 0


def cmd_summary(_args):
    data = read_state()
    features = data["features"]
    active = [f for f in features if f["status"] == "in_progress"]
    nxt = next_feature(data)
    print(
        json.dumps(
            {
                "project": data.get("project"),
                "total": len(features),
                "passing": sum(1 for f in features if f["status"] == "passing"),
                "blocked": sum(1 for f in features if f["status"] == "blocked"),
                "in_progress": active[0]["id"] if active else None,
                "next": nxt["id"] if nxt else None,
                "next_title": nxt["title"] if nxt else None,
            }
        )
    )
    return 0


def cmd_set_status(args):
    if args.status not in ("not_started", "in_progress", "blocked", "passing"):
        sys.exit("E020: invalid status " + args.status)
    if args.status == "passing" and not args.force:
        sys.exit("E021: refusing to set passing by hand; use ./scripts/gate.sh pass <id> -- <verification command>")
    data = read_state()
    if args.status == "in_progress":
        for feature in data["features"]:
            if feature["status"] == "in_progress" and feature["id"] != args.id:
                sys.exit("E022: " + feature["id"] + " is already in_progress; finish or block it first (WIP=1)")
    feature = find(data, args.id)
    previous = feature["status"]
    feature["status"] = args.status
    if args.note:
        feature["notes"] = args.note
    stamp(data)
    save(FEATURES, data)
    emit_transition(args.id, previous, args.status, args.note)
    print("OK: " + args.id + " -> " + args.status)
    return 0


def emit_transition(feature_id, previous, current, note=""):
    if eventlib is None:
        return
    try:
        if previous == "passing" and current == "in_progress":
            eventlib.emit(ROOT, "feature.reopen", {"feature": feature_id})
        elif previous == "passing" and current == "not_started":
            eventlib.emit(ROOT, "feature.reset", {"feature": feature_id, "reason": note})
        elif current == "in_progress":
            eventlib.emit(ROOT, "feature.start", {"feature": feature_id})
        elif current == "blocked":
            eventlib.emit(ROOT, "feature.block", {"feature": feature_id, "reason": note})
        elif current == "passing":
            eventlib.emit(ROOT, "feature.pass", {"feature": feature_id})
    except Exception:
        pass


def cmd_add_evidence(args):
    data = read_state()
    feature = find(data, args.id)
    entry = {
        "command": args.command,
        "exit": args.exit,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if args.commit:
        entry["commit"] = args.commit
    if args.digest:
        entry["output_digest"] = args.digest
    if args.notes:
        entry["notes"] = args.notes
    feature["evidence"].append(entry)
    stamp(data)
    save(FEATURES, data)
    print("OK: evidence appended to " + args.id)
    return 0


def stamp(data):
    data["last_updated"] = datetime.date.today().isoformat()


def cmd_passing_recent(args):
    """Emit '<id>\t<command>' for recently passing features, newest evidence first.

    The regression gate exists because a passing feature can silently break while
    the agent works on the next one. Re-running one or two of them before starting
    new work is cheap; discovering it three features later is not.
    """
    data = read_state()
    passing = [f for f in data["features"] if f["status"] == "passing" and f["evidence"]]
    passing.sort(key=lambda f: f["evidence"][-1].get("timestamp", ""), reverse=True)
    for feature in passing[: args.limit]:
        print(feature["id"] + "\t" + feature["evidence"][-1]["command"])
    return 0


def cmd_stats(_args):
    data = read_state()
    total = len(data["features"])
    passing = sum(1 for f in data["features"] if f["status"] == "passing")
    print(json.dumps({"passing": passing, "total": total, "ratio": round(passing / total, 3) if total else 0}))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Feature-state authority for the harness")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate").set_defaults(func=cmd_validate)
    check = sub.add_parser("check")
    check.add_argument("--json", action="store_true")
    check.set_defaults(func=cmd_check)
    nxt = sub.add_parser("next")
    nxt.add_argument("--json", action="store_true")
    nxt.set_defaults(func=cmd_next)
    sub.add_parser("summary").set_defaults(func=cmd_summary)
    sub.add_parser("stats").set_defaults(func=cmd_stats)
    recent = sub.add_parser("passing-recent")
    recent.add_argument("--limit", type=int, default=2)
    recent.set_defaults(func=cmd_passing_recent)

    set_status = sub.add_parser("set-status")
    set_status.add_argument("id")
    set_status.add_argument("status")
    set_status.add_argument("--note", default="")
    set_status.add_argument("--force", action="store_true")
    set_status.set_defaults(func=cmd_set_status)

    evidence = sub.add_parser("add-evidence")
    evidence.add_argument("id")
    evidence.add_argument("--command", required=True)
    evidence.add_argument("--exit", type=int, required=True)
    evidence.add_argument("--commit", default="")
    evidence.add_argument("--digest", default="")
    evidence.add_argument("--notes", default="")
    evidence.set_defaults(func=cmd_add_evidence)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())