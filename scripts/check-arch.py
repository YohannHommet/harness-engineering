#!/usr/bin/env python3
"""Architecture invariants as an executable check.

Review comments evaporate; a check does not. Every rule here is data
(.harness/arch-rules.json), every failure prints WHAT broke, WHY it matters and
HOW to fix it, because a failure message that carries the remediation is the
cheapest instruction a harness can deliver.

Rule shape:
  {
    "id": "A-001",
    "description": "UI must not import the repository layer directly",
    "glob": "src/ui/**/*.{ts,tsx}",
    "forbid": ["/repo/", "/service/"],
    "why": "bypasses the service contract and couples the view to storage",
    "fix": "call the service, or add a method to the service interface"
  }

Exit 0 when every rule holds, 1 when any rule is violated.
"""
import fnmatch
import json
import os
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = os.path.join(ROOT, ".harness", "arch-rules.json")
SKIP_DIRS = {".git", "node_modules", "dist", "build", "target", ".venv", "__pycache__", ".harness"}


def load_rules():
    if not os.path.exists(RULES):
        return None
    with open(RULES, "r", encoding="utf-8") as fh:
        return json.load(fh)


def expand(glob_pattern):
    """Match a glob against repository paths using fnmatch on the relative path."""
    matches = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            absolute = os.path.join(dirpath, name)
            relative = os.path.relpath(absolute, ROOT).replace(os.sep, "/")
            if fnmatch.fnmatch(relative, glob_pattern):
                matches.append(relative)
    return matches


def main():
    data = load_rules()
    if data is None:
        print("arch-rules.json missing: skipping architecture invariants")
        return 0
    rules = data.get("rules", [])
    if not rules:
        print("architecture: no invariants declared yet (.harness/arch-rules.json)")
        return 0

    violations = 0
    for rule in rules:
        rule_id = rule.get("id", "A-???")
        targets = expand(rule.get("glob", "**/*"))
        forbidden = rule.get("forbid", [])
        hits = []
        for relative in targets:
            try:
                with open(os.path.join(ROOT, relative), "r", encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            for token in forbidden:
                if token and token in text:
                    for number, line in enumerate(text.splitlines(), 1):
                        if token in line:
                            hits.append((relative, number, line.strip()[:120]))
                            break
        if hits:
            violations += 1
            print("FAIL " + rule_id + ": " + rule.get("description", ""))
            for relative, number, line in hits[:5]:
                print("  " + relative + ":" + str(number) + "  " + line)
            if rule.get("why"):
                print("  why: " + rule["why"])
            if rule.get("fix"):
                print("  fix: " + rule["fix"])
        else:
            print("PASS " + rule_id + ": " + rule.get("description", ""))

    if violations:
        print(str(violations) + " architecture rule(s) violated")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
