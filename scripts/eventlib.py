#!/usr/bin/env python3
"""Shared writer for the append-only event ledger (.harness/events.jsonl).

Kept in scripts/ (not lib/) so it ships with every scaffolded project.
"""
import datetime
import json
import os

SCHEMA = 1
KNOWN = {
    "feature.start", "feature.block", "feature.reopen", "feature.reset", "feature.pass",
    "gate.pass", "gate.fail", "gate.regress", "gate.regress_ok",
    "verify.run", "session.end", "upgrade.run", "merge.conflict",
    "context.warn", "context.alert", "context.ok",
    "failure.logged",
}


def ledger_path(root):
    return os.path.join(root, ".harness", "events.jsonl")


def emit(root, kind, fields=None, strict=False):
    """Append one event. Returns 0 on success, 1 on a rejected event."""
    if kind not in KNOWN:
        message = "unknown event type: " + kind
        if strict:
            raise ValueError(message)
        return 1
    record = {
        "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "type": kind,
        "schema": SCHEMA,
    }
    for key, value in (fields or {}).items():
        if value is not None:
            record[key] = value
    try:
        path = ledger_path(root)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return 0
    except OSError:
        if strict:
            raise
        return 0
