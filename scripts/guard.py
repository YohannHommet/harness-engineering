#!/usr/bin/env python3
"""Pre-tool policy: a fail-closed execution boundary written as code.

No host configuration ships with this repository. Wire the guard wherever your runtime
offers a pre-execution hook, and treat exit 2 as "block, and show the reason":

    <runtime hook>  python3 scripts/guard.py
    <json consumer> python3 scripts/guard.py --json

Rules come from .harness/config.json (guards.deny, guards.ask) plus a small built-in floor
of operations no repository should allow an unattended agent to run. The check is
deliberately stateless: a cached permission decision is a security bug, because the same
command can be dangerous in a different context.

    ./scripts/guard.py --command "rm -rf /"     # exit 2
    ./scripts/guard.py --command "ls -la"       # exit 0
    ./scripts/guard.py --stdin-json < hook.json
"""
import argparse
import json
import os
import re
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, ".harness", "config.json")

BUILTIN_DENY = [
    (r"\brm\s+-[a-zA-Z]*[rf]+[a-zA-Z]*\s+(/|~|\$HOME|\*|\.\.?|/etc|/usr|/bin|/sbin|/var|/root)(/|\s|$)", "recursive deletion of a system, home or wildcard path"),
    (r"\brm\s+-[a-zA-Z]*[rf]+[a-zA-Z]*\s+[^|;&]*\.git(/|\s|$)", "deleting .git destroys the system of record"),
    (r"\bdd\s+if=.*of=/dev/(sd|nvme|vd|hd)", "writing raw block devices"),
    (r"\bmkfs(\.[a-zA-Z0-9]+)?\s+", "formatting a filesystem"),
    (r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", "fork bomb"),
    (r"\bgit\s+push\s+.*--force.*\b(main|master)\b", "force-pushing a main branch"),
    (r"\bchmod\s+-R\s+777\s+/", "world-writable root"),
]
BUILTIN_ASK = [
    (r"\bgit\s+push\s+.*(--force|-f)\b", "force push"),
    (r"\bgit\s+reset\s+--hard\b", "hard reset discards unverified work"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*[fd]", "git clean deletes untracked work"),
    (r"\bnpm\s+publish\b|\bcargo\s+publish\b|\btwine\s+upload\b", "publishing a package"),
    (r"\b(curl|wget)\s+[^|]*\|\s*(ba)?sh", "piping a download into a shell"),
    (r"\brm\s+-[a-zA-Z]*[rf]+", "recursive deletion"),
    (r"\bdocker\s+system\s+prune\b", "pruning docker state"),
]
SENSITIVE_PATHS = [
    (r"^/etc/", "system configuration path"),
    (r"^/usr/", "system binary path"),
    (r"/\.ssh/", "SSH material"),
    (r"/\.aws/", "cloud credentials"),
    (r"/\.config/gh/", "GitHub credentials"),
    (r"/\.gnupg/", "GPG material"),
]
PROTECTED_STATE = ".harness/features.json"


def load_config():
    try:
        with open(CONFIG, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}


def decide(command, paths, config):
    guards = config.get("guards", {}) or {}
    deny = [(pattern, "configured deny rule") for pattern in guards.get("deny", [])]
    ask = [(pattern, "configured ask rule") for pattern in guards.get("ask", [])]
    deny.extend(BUILTIN_DENY)
    ask.extend(BUILTIN_ASK)

    segments = [part.strip() for part in re.split(r"&&|\|\||[;|]", command) if part.strip()] if command else []
    candidates = ([command] + segments) if command else []

    for pattern, reason in deny:
        for candidate in candidates:
            if candidate and re.search(pattern, candidate):
                return "deny", reason
    for path in paths:
        resolved = os.path.abspath(os.path.expanduser(path))
        for pattern, reason in SENSITIVE_PATHS:
            if re.search(pattern, resolved):
                return "deny", reason
        if resolved.endswith(PROTECTED_STATE):
            return "ask", "feature state changes through ./scripts/gate.sh, never by direct edit"
    for pattern, reason in ask:
        for candidate in candidates:
            if candidate and re.search(pattern, candidate):
                return "ask", reason
    return "allow", ""


def main():
    parser = argparse.ArgumentParser(description="Pre-tool policy for the harness")
    parser.add_argument("--command", default="")
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--stdin-json", action="store_true")
    parser.add_argument("--json", action="store_true", help="also print a machine-readable decision")
    args = parser.parse_args()

    command = args.command
    paths = list(args.path)

    if args.stdin_json or (not command and not paths and not sys.stdin.isatty()):
        raw = sys.stdin.read().strip()
        if raw:
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = {}
            tool_input = payload.get("tool_input") or payload
            command = command or str(tool_input.get("command", ""))
            for key in ("file_path", "path", "notebook_path"):
                if tool_input.get(key):
                    paths.append(str(tool_input[key]))

    verdict, reason = decide(command, paths, load_config())

    if args.json:
        print(json.dumps({"decision": verdict, "reason": reason}))

    if verdict == "deny":
        sys.stderr.write("harness guard denied: " + reason + "\n")
        return 2
    if verdict == "ask":
        sys.stderr.write("harness guard requires human approval: " + reason + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
