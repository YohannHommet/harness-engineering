#!/usr/bin/env python3
"""Report links and file references in a Markdown file whose target does not exist.

Dead pointers are the cheapest way for a harness to rot: the entry file keeps
telling the agent to read a document that was renamed or deleted.
"""
import os
import re
import sys

HOST_NAMES = {
    "AGENTS.md", "CLAUDE.md", "GEMINI.md",
    "AGENTS.local.md", "CLAUDE.local.md",
    "SKILL.md", "settings.json", "plugin.json", "hooks.json", "config.toml",
}

missing = set()


def repo_root(start):
    """Walk up to the directory that owns the harness, so docs/ can use repo paths."""
    current = start
    while True:
        if os.path.exists(os.path.join(current, "AGENTS.md")) or os.path.exists(os.path.join(current, ".git")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return start
        current = parent
for path in sys.argv[1:]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        continue
    base = os.path.dirname(os.path.abspath(path))
    root = repo_root(base)

    def resolvable(target):
        candidates = [
            os.path.join(base, target),
            os.path.join(root, target),
            os.path.join(root, "scripts", target),
        ]
        for candidate in candidates:
            if os.path.exists(os.path.normpath(candidate)):
                return True
        return False
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        clean = target.strip()
        if clean.startswith(("http://", "https://", "mailto:", "#", "file://")):
            continue
        clean = clean.split("#")[0]
        if not clean:
            continue
        if os.path.basename(clean) in HOST_NAMES:
            continue
        if not resolvable(clean):
            missing.add(clean)
    for target in re.findall(r"`([A-Za-z0-9_./-]+\.(?:md|json|sh|py|ya?ml|toml))`", text):
        if target.startswith(("http", "~")):
            continue
        if os.path.basename(target) in HOST_NAMES:
            continue
        if not resolvable(target):
            missing.add(target)

for item in sorted(missing):
    print(item)
sys.exit(1 if missing else 0)