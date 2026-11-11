#!/usr/bin/env python3
"""Validate the repository against the portable agent conventions it claims to follow.

Two public conventions, no vendor configuration:

  AGENTS.md       the instruction file format (agents.md)
  .agents/        rules, skills (SKILL.md), personas - the Agent Skills convention

The check is deliberately strict about the things that fail silently: a skill whose
folder and frontmatter name disagree, a nested SKILL.md no runtime discovers, an
instruction file over budget, a rule without a description, a dead pointer.

    ./scripts/check-layout.py
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDGET = os.path.join(ROOT, ".harness", "budget.json")
NAME = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)
DESCRIPTION = re.compile(r"^description:\s*(.+)$", re.MULTILINE)

problems = []


def limits():
    try:
        with open(BUDGET, "r", encoding="utf-8") as handle:
            return json.load(handle).get("limits", {}).get("context", {})
    except (OSError, json.JSONDecodeError):
        return {}


def frontmatter(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    fields = {}
    for line in text[3:end].splitlines():
        if not line.strip() or line.strip().startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields


def check_instruction_file():
    path = os.path.join(ROOT, "AGENTS.md")
    if not os.path.exists(path):
        problems.append("AGENTS.md missing: it is the only instruction file the conventions require")
        return
    size = os.path.getsize(path)
    cap = limits().get("entry_file_max_bytes", 6144)
    if size > cap:
        problems.append("AGENTS.md is " + str(size) + " bytes (budget " + str(cap) + "); move detail into docs/")
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    if text.startswith("---"):
        problems.append("AGENTS.md must not carry frontmatter: it is rendered as text by many consumers")


def check_rules():
    directory = os.path.join(ROOT, ".agents", "rules")
    if not os.path.isdir(directory):
        problems.append(".agents/rules missing")
        return
    cap = limits().get("rule_file_max_bytes", 10240)
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(directory, name)
        relative = ".agents/rules/" + name
        if os.path.getsize(path) > cap:
            problems.append(relative + " exceeds " + str(cap) + " bytes")
        fields = frontmatter(open(path, "r", encoding="utf-8", errors="replace").read())
        if fields is None:
            problems.append(relative + " has no frontmatter; at least a description is required")
            continue
        if not fields.get("description"):
            problems.append(relative + " has no description")
        for key in fields:
            if re.search(r"[a-z][A-Z]", key):
                problems.append(relative + ": frontmatter key '" + key + "' is camelCase; use snake_case")


def check_skills():
    directory = os.path.join(ROOT, ".agents", "skills")
    if not os.path.isdir(directory):
        problems.append(".agents/skills missing")
        return
    for name in sorted(os.listdir(directory)):
        path = os.path.join(directory, name)
        relative = ".agents/skills/" + name
        if not os.path.isdir(path):
            problems.append(relative + ": skills must be directories containing SKILL.md")
            continue
        skill = os.path.join(path, "SKILL.md")
        if not os.path.exists(skill):
            problems.append(relative + ": missing SKILL.md")
            continue
        text = open(skill, "r", encoding="utf-8", errors="replace").read()
        fields = frontmatter(text)
        if fields is None:
            problems.append(relative + "/SKILL.md: missing frontmatter (name, description)")
            continue
        if fields.get("name") != name:
            problems.append(relative + "/SKILL.md: frontmatter name does not match the folder")
        description = fields.get("description", "")
        if not description:
            problems.append(relative + "/SKILL.md: missing description")
        elif len(description) > 200:
            problems.append(relative + "/SKILL.md: description is " + str(len(description)) +
                            " chars; it is always-on context, front-load the trigger")
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, ".agents")):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        if "SKILL.md" in filenames:
            relative = os.path.relpath(os.path.join(dirpath, "SKILL.md"), ROOT).replace(os.sep, "/")
            if relative.count("/") != 3:
                problems.append(relative + ": nested skills are not discovered by conforming runtimes")


def check_personas():
    directory = os.path.join(ROOT, ".agents", "agents")
    if not os.path.isdir(directory):
        return
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".md"):
            continue
        relative = ".agents/agents/" + name
        fields = frontmatter(open(os.path.join(directory, name), "r", encoding="utf-8", errors="replace").read())
        if fields is None or not fields.get("name") or not fields.get("description"):
            problems.append(relative + ": personas need name and description in frontmatter")


def required_from_config():
    path = os.path.join(ROOT, ".harness", "config.json")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle).get("harness", {}) or {}
    except (OSError, json.JSONDecodeError):
        return {}


def check_required():
    harness = required_from_config()
    skills = os.path.join(ROOT, ".agents", "skills")
    if os.path.isdir(skills):
        for name in harness.get("required_skills", []):
            if not os.path.exists(os.path.join(skills, name, "SKILL.md")):
                problems.append("missing required skill: .agents/skills/" + name)
    rules = os.path.join(ROOT, ".agents", "rules")
    if os.path.isdir(rules):
        for name in harness.get("required_rules", []):
            if not os.path.exists(os.path.join(rules, name)):
                problems.append("missing required rule: .agents/rules/" + name)


def check_state():
    required = ["config.json", "features.json", "progress.md", "budget.json"]
    for name in required:
        if not os.path.exists(os.path.join(ROOT, ".harness", name)):
            problems.append(".harness/" + name + " missing")


def check_pointers():
    script = os.path.join(ROOT, "scripts", "links.py")
    if not os.path.exists(script):
        return
    result = subprocess.run([sys.executable, script, os.path.join(ROOT, "AGENTS.md")],
                            capture_output=True, text=True)
    for line in result.stdout.splitlines():
        if line.strip():
            problems.append("AGENTS.md points at a missing path: " + line.strip())


def main():
    check_instruction_file()
    check_rules()
    check_skills()
    check_personas()
    check_required()
    check_state()
    check_pointers()
    for problem in problems:
        print("FAIL " + problem)
    if problems:
        return 1
    print("layout ok: AGENTS.md + .agents conventions satisfied")
    return 0


if __name__ == "__main__":
    sys.exit(main())