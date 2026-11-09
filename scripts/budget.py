#!/usr/bin/env python3
"""Count what the entry file actually asks the model to obey.

The constraint is instruction budget, not line count: a model can hold roughly
150-200 competing instructions before compliance degrades, and the host's own
system prompt already consumes part of that budget. Two files of the same length
are not equal if one is 60 imperative bullets and the other is 60 lines of prose.
"""
import json
import os
import re
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDGET = os.path.join(ROOT, ".harness", "budget.json")

IMPERATIVE = re.compile(
    r"\b(must|must not|never|always|do not|don't|only|prefer|avoid|require[d]?|forbid(?:den)?|ensure|stop)\b",
    re.IGNORECASE,
)


def limits():
    try:
        with open(BUDGET, "r", encoding="utf-8") as fh:
            return json.load(fh).get("limits", {}).get("context", {})
    except (OSError, json.JSONDecodeError):
        return {}


def measure(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return None
    lines = [line for line in text.splitlines() if line.strip()]
    bullets = [line for line in lines if re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", line)]
    imperatives = sum(len(IMPERATIVE.findall(line)) for line in lines)
    return {
        "path": os.path.relpath(path, ROOT),
        "bytes": len(text.encode("utf-8")),
        "lines": len(lines),
        "bullets": len(bullets),
        "imperative_hits": imperatives,
        "instructions": len(bullets) + (1 if imperatives else 0),
    }


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "AGENTS.md"
    data = measure(os.path.join(ROOT, target))
    if data is None:
        print("MISSING " + target)
        return 1
    ctx = limits()
    max_instr = ctx.get("instructions_max_entry", 80)
    max_lines = ctx.get("entry_file_max_lines", 60)
    max_bytes = ctx.get("entry_file_max_bytes", 6144)
    print(json.dumps(data))
    problems = []
    if data["instructions"] > max_instr:
        problems.append("instructions %s > %s" % (data["instructions"], max_instr))
    if data["lines"] > max_lines:
        problems.append("non-empty lines %s > %s" % (data["lines"], max_lines))
    if data["bytes"] > max_bytes:
        problems.append("bytes %s > %s" % (data["bytes"], max_bytes))
    for problem in problems:
        print("OVER BUDGET: " + problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
