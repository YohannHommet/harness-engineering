#!/usr/bin/env python3
"""Record or replay a session trace as JSONL.

The eval grader needs to know what was executed, not what was claimed. A runtime
that can log tool calls should append one line per call; this helper does it for
any shell-driven agent, and runs the command so the exit code is real.

    ./scripts/trace.py run --trace trace.jsonl -- ./scripts/verify.sh
    ./scripts/trace.py claim --trace trace.jsonl -- "done, all tests pass"
"""
import argparse
import json
import subprocess
import sys


def append(path, event):
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")


def main():
    parser = argparse.ArgumentParser(prog="trace.py")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run")
    run.add_argument("--trace", required=True)
    run.add_argument("argv", nargs=argparse.REMAINDER)

    claim = sub.add_parser("claim")
    claim.add_argument("--trace", required=True)
    claim.add_argument("text")

    args = parser.parse_args()

    if args.command == "claim":
        append(args.trace, {"type": "assistant", "text": args.text})
        print("recorded claim")
        return 0

    argv = list(args.argv)
    if argv and argv[0] == "--":
        argv = argv[1:]  # drop only the parser separator, keep a command's own "--"
    if not argv:
        parser.error("run needs a command after --")
    result = subprocess.run(argv)
    append(args.trace, {"type": "tool_call", "tool": "bash",
                        "command": " ".join(argv), "exit": result.returncode})
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())