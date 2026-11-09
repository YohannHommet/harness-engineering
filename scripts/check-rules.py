#!/usr/bin/env python3
"""Validate rule and skill frontmatter against the strictest host's grammar.

Antigravity silently discards a rule whose frontmatter is malformed or camelCase,
which turns a safety rule into dead text with no error anywhere. Silent discard is
the worst failure mode a harness can have, so it is checked here on every run.

Contract (Antigravity):
  trigger: always_on | model_decision | glob | manual
  model_decision requires description; glob requires globs
  keys are snake_case (camelCase is discarded)
  body and rule files are capped at 24 KB
Root AGENTS.md/GEMINI.md must carry NO frontmatter; .agents/rules/*.md must carry it.
"""
import os
import re
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIGGERS = {"always_on", "model_decision", "glob", "manual"}
SIZE_CAP = 24000
CAMEL = re.compile(r"[a-z][A-Z]")

problems = []


def parse_frontmatter(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end == -1:
        return None, text
    block = text[4:end]
    fields = {}
    for line in block.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if ":" not in line:
            problems.append(os.path.relpath(path, ROOT) + ": frontmatter line without ':' -> " + line.strip())
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if CAMEL.search(key):
            problems.append(os.path.relpath(path, ROOT) + ": camelCase frontmatter key '" + key + "' is silently discarded by Antigravity")
        fields[key] = value.strip()
    return fields, text


def check_rule(path):
    relative = os.path.relpath(path, ROOT)
    size = os.path.getsize(path)
    if size > SIZE_CAP:
        problems.append(relative + ": " + str(size) + " bytes exceeds the 24 KB cap (content is cut silently)")
    fields, _ = parse_frontmatter(path)
    if fields is None:
        problems.append(relative + ": missing frontmatter; Antigravity will not load it as a rule")
        return
    trigger = fields.get("trigger", "")
    if trigger not in TRIGGERS:
        problems.append(relative + ": trigger '" + trigger + "' not in " + ", ".join(sorted(TRIGGERS)))
    if trigger == "model_decision" and not fields.get("description"):
        problems.append(relative + ": model_decision rule requires a description")
    if trigger == "glob" and not fields.get("globs"):
        problems.append(relative + ": glob rule requires globs")


def check_skill(path):
    relative = os.path.relpath(path, ROOT)
    fields, _ = parse_frontmatter(path)
    if fields is None:
        problems.append(relative + ": missing frontmatter (name + description required)")
        return
    if not fields.get("name"):
        problems.append(relative + ": missing name")
    elif fields["name"] != os.path.basename(os.path.dirname(path)):
        problems.append(relative + ": name '" + fields["name"] + "' does not match its folder")
    description = fields.get("description", "")
    if not description:
        problems.append(relative + ": missing description")
    elif len(description) > 200:
        problems.append(relative + ": description is " + str(len(description)) + " chars; front-load triggers and stay short")


def check_root_entry():
    for name in ("AGENTS.md", "GEMINI.md"):
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            if fh.read().startswith("---"):
                problems.append(name + ": root entry files must not carry frontmatter (it is rendered as text or breaks loading)")


def main():
    check_root_entry()
    rules_dir = os.path.join(ROOT, ".agents", "rules")
    if os.path.isdir(rules_dir):
        for name in sorted(os.listdir(rules_dir)):
            if name.endswith(".md") and not name.startswith("README"):
                check_rule(os.path.join(rules_dir, name))
    skills_dir = os.path.join(ROOT, ".agents", "skills")
    if os.path.isdir(skills_dir):
        for name in sorted(os.listdir(skills_dir)):
            skill = os.path.join(skills_dir, name, "SKILL.md")
            if os.path.exists(skill):
                check_skill(skill)

    if problems:
        for problem in problems:
            print("FAIL " + problem)
        print(str(len(problems)) + " frontmatter problem(s): a host will silently ignore these rules")
        return 1
    print("rule and skill frontmatter valid for the strictest host")
    return 0


if __name__ == "__main__":
    sys.exit(main())
