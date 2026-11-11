#!/usr/bin/env python3
"""Tiny renderer: {{variable}} substitution with a hard failure on unknowns.

A renderer that silently leaves a placeholder behind produces a file that looks
finished and is not; that is the dead-placeholder anti-pattern. Unknown keys raise.
"""
import re

PLACEHOLDER = re.compile(r"\{\{([a-z_][a-z0-9_]*)\}\}")


class RenderError(Exception):
    pass


def required_placeholders(text):
    return sorted(set(PLACEHOLDER.findall(text)))


def render(text, values):
    missing = sorted({name for name in PLACEHOLDER.findall(text) if name not in values})
    if missing:
        raise RenderError("unresolved placeholders: " + ", ".join(missing))

    def substitute(match):
        return str(values[match.group(1)])

    return PLACEHOLDER.sub(substitute, text)


def read_template(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def unresolved_markers(text):
    """Fill markers a human or agent still has to resolve."""
    markers = []
    for line in text.splitlines():
        stripped = line.strip()
        if "[NEEDS CLARIFICATION" in stripped or stripped.startswith("<!-- ACTION REQUIRED"):
            markers.append(stripped[:120])
    return markers
