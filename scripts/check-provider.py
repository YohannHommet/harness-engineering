#!/usr/bin/env python3
"""Verify that the repository matches the provider contract it was scaffolded for.

Silent host failures are the reason this exists: a file the host never reads looks
identical to a file it reads, and a file it does read but that is forbidden for the
chosen provider is worse than missing. Both are caught here.

    ./scripts/check-provider.py
"""
import json
import os
import re
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRACT = os.path.join(ROOT, ".harness", "provider.json")
SKILL_NAME = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)
DESCRIPTION = re.compile(r"^description:\s*(.+)$", re.MULTILINE)


def load():
    if not os.path.exists(CONTRACT):
        print("no .harness/provider.json: run ./scaffold.sh init or scaffold.sh self")
        return None
    with open(CONTRACT, "r", encoding="utf-8") as handle:
        return json.load(handle)


def main():
    contract = load()
    if contract is None:
        return 1
    problems = []

    for relative in contract.get("forbidden", []):
        candidate = os.path.join(ROOT, relative.rstrip("/"))
        if os.path.exists(candidate):
            problems.append("forbidden for provider " + str(contract.get("provider")) + ": " + relative)

    required = ["AGENTS.md", ".agents/skills", ".agents/rules"]
    for relative in required + ["docs/" + entry for entry in contract.get("docs", [])]:
        if not os.path.exists(os.path.join(ROOT, relative)):
            problems.append("missing for provider contract: " + relative)

    skills_root = os.path.join(ROOT, ".agents", "skills")
    if os.path.isdir(skills_root):
        for name in sorted(os.listdir(skills_root)):
            skill = os.path.join(skills_root, name, "SKILL.md")
            if not os.path.isdir(os.path.join(skills_root, name)):
                problems.append(".agents/skills/" + name + ": skills must be directories with SKILL.md")
                continue
            if not os.path.exists(skill):
                problems.append(".agents/skills/" + name + ": missing SKILL.md")
                continue
            text = open(skill, "r", encoding="utf-8", errors="replace").read()
            match = SKILL_NAME.search(text)
            if not match:
                problems.append(".agents/skills/" + name + "/SKILL.md: missing name in frontmatter")
            elif match.group(1).strip("'\"") != name:
                problems.append(".agents/skills/" + name + "/SKILL.md: name does not match its folder")
            description = DESCRIPTION.search(text)
            if not description:
                problems.append(".agents/skills/" + name + "/SKILL.md: missing description")
            elif len(description.group(1)) > 200:
                problems.append(".agents/skills/" + name + "/SKILL.md: description over 200 chars; it is always-on context")

    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, ".agents")):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name != "SKILL.md":
                continue
            relative = os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/")
            if relative.count("/") != 3:
                problems.append(relative + ": nested skills are not discovered by the supported hosts")

    for skill in contract.get("required_skills", []):
        if not os.path.exists(os.path.join(skills_root, skill, "SKILL.md")):
            problems.append("missing required skill: .agents/skills/" + skill)

    for problem in problems:
        print("FAIL " + problem)
    if problems:
        return 1
    print("provider contract ok (" + str(contract.get("provider")) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())