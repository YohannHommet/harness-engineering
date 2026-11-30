#!/usr/bin/env python3
"""Append-only event ledger CLI: the primitive the consolidation loop needs.

    ./scripts/event.py emit gate.pass feature=F-001 exit=0 duration_ms=812
    ./scripts/event.py tail --n 5
    ./scripts/event.py path

Telemetry never breaks the work it observes: a write failure is reported and exits
0 unless --strict is given (the self-tests use --strict).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eventlib

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(HERE)


def parse_value(raw):
    return raw if raw in ("",) else __import__("json").loads(raw) if raw.lstrip("-").isdigit() or raw in ("true", "false", "null") or raw.startswith(("{", "[")) else raw


def main():
    parser = argparse.ArgumentParser(prog="event.py")
    sub = parser.add_subparsers(dest="command", required=True)
    emit_cmd = sub.add_parser("emit")
    emit_cmd.add_argument("kind")
    emit_cmd.add_argument("fields", nargs="*")
    emit_cmd.add_argument("--strict", action="store_true")
    tail = sub.add_parser("tail")
    tail.add_argument("--n", type=int, default=10)
    sub.add_parser("path")
    args = parser.parse_args()

    if args.command == "path":
        print(eventlib.ledger_path(ROOT))
        return 0
    if args.command == "tail":
        path = eventlib.ledger_path(ROOT)
        if not os.path.exists(path):
            print("(no events yet)")
            return 0
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle.readlines()[-args.n:]:
                print(line.rstrip())
        return 0

    fields = {}
    for item in args.fields:
        if "=" not in item:
            sys.stderr.write("event: ignoring malformed field '" + item + "'\n")
            continue
        key, raw = item.split("=", 1)
        fields[key] = parse_value(raw)
    try:
        status = eventlib.emit(ROOT, args.kind, fields, strict=args.strict)
    except ValueError as error:
        sys.exit(str(error))
    return status


if __name__ == "__main__":
    sys.exit(main())
