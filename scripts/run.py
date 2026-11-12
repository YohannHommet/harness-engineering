#!/usr/bin/env python3
"""Run one command under the harness guard.

The guard reads the environment contract, so it works with any runtime that can
export two integers:

    HARNESS_CONTEXT_USED    tokens currently used by the conversation
    HARNESS_CONTEXT_WINDOW   the model window (falls back to .harness/config.json)

Rules:
  - at or above the alert threshold: the command is NOT executed, exit 2, and the
    message says to run ./scripts/resume.sh and reset;
  - between warning and alert: a warning on stderr, the command still runs;
  - no usage exported: advisory only, the command runs (use --require-context to
    refuse that case).

    ./scripts/run.py -- npm test
    HARNESS_CONTEXT_USED=600000 ./scripts/run.py -- npm test   # blocked at 60%
"""
import json
import os
import subprocess
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, ".harness", "config.json")


def context():
    try:
        with open(CONFIG, "r", encoding="utf-8") as handle:
            return json.load(handle).get("context", {}) or {}
    except (OSError, json.JSONDecodeError):
        return {}


def evaluate():
    config = context()
    used_raw = os.environ.get("HARNESS_CONTEXT_USED", "").strip()
    window_raw = os.environ.get("HARNESS_CONTEXT_WINDOW", "").strip() or str(config.get("window_tokens", 1000000))
    warn = int(config.get("warning_at_percent", 40))
    alert = int(config.get("alert_at_percent", 55))
    if not used_raw:
        return "unknown", 0, warn, alert
    try:
        used = int(used_raw)
        window = int(window_raw)
    except ValueError:
        return "invalid", 0, warn, alert
    percent = used * 100 // window
    if percent >= alert:
        return "alert", percent, warn, alert
    if percent >= warn:
        return "warn", percent, warn, alert
    return "ok", percent, warn, alert


def main(argv):
    require_context = False
    if argv and argv[0] == "--require-context":
        require_context = True
        argv = argv[1:]
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        sys.stderr.write("usage: run.py [--require-context] -- <command> [args...]\n")
        return 64

    state, percent, warn, alert = evaluate()
    if state == "invalid":
        sys.stderr.write("harness guard: HARNESS_CONTEXT_USED must be an integer\n")
        return 2
    if state == "unknown" and require_context:
        sys.stderr.write("harness guard: --require-context set but HARNESS_CONTEXT_USED is not exported\n")
        return 2
    if state == "alert":
        sys.stderr.write(
            "harness guard: context at " + str(percent) + "% (alert " + str(alert) + "%).\n"
            "Run ./scripts/resume.sh, reset the conversation, paste the prompt, then retry.\n"
        )
        return 2
    if state == "warn":
        sys.stderr.write("harness guard: context at " + str(percent) + "% (warn " + str(warn) + "%); finish this step only.\n")

    return subprocess.run(argv).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
