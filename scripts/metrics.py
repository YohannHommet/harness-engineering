#!/usr/bin/env python3
"""Derive metrics from the event ledger, the feature state and the failure log.

The consolidation loop needs counts, not impressions. This reads what the harness
already recorded and writes two artifacts:

    .harness/metrics.json   machine-readable, for the consolidation pass
    docs/metrics.md         readable report with the decision each number implies

Nothing here is injected into an agent context; it is read on demand.

    ./scripts/metrics.py              write both artifacts and print a summary
    ./scripts/metrics.py --json       print the JSON only
    ./scripts/metrics.py --check      exit 1 when there is no history
"""
import argparse
import datetime
import json
import os
import re
import sys

ROOT = os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, ".harness", "events.jsonl")
FEATURES = os.path.join(ROOT, ".harness", "features.json")
FAILURE_LOG = os.path.join(ROOT, "docs", "failure-log.md")
OUT_JSON = os.path.join(ROOT, ".harness", "metrics.json")
OUT_MD = os.path.join(ROOT, "docs", "metrics.md")
HISTORY = os.path.join(ROOT, ".harness", "metrics-history.jsonl")

META = re.compile(r"<!--\s*meta:\s*(\{.*?\})\s*-->")


def load_events():
    events = []
    if not os.path.exists(LEDGER):
        return events
    with open(LEDGER, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def load_features():
    try:
        with open(FEATURES, "r", encoding="utf-8") as handle:
            return json.load(handle).get("features", [])
    except (OSError, json.JSONDecodeError):
        return []


def failure_meta():
    entries = []
    if not os.path.exists(FAILURE_LOG):
        return entries
    with open(FAILURE_LOG, "r", encoding="utf-8") as handle:
        for line in handle:
            match = META.search(line)
            if match:
                try:
                    entries.append(json.loads(match.group(1)))
                except json.JSONDecodeError:
                    continue
    return entries


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return ordered[index]


def ms_between(start, end):
    try:
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        delta = (datetime.datetime.strptime(end, fmt) - datetime.datetime.strptime(start, fmt))
        return int(delta.total_seconds() * 1000)
    except (ValueError, TypeError):
        return None


def compute():
    events = load_events()
    features = load_features()
    by_type = {}
    for event in events:
        by_type.setdefault(event.get("type"), []).append(event)

    starts, passes, fails = {}, {}, {}
    for event in by_type.get("feature.start", []):
        starts.setdefault(event.get("feature"), event["ts"])
    for event in by_type.get("gate.pass", []):
        passes.setdefault(event.get("feature"), event["ts"])
    for event in by_type.get("gate.fail", []):
        fails.setdefault(event.get("feature"), []).append(event["ts"])

    attempted = set(passes) | set(fails)
    first_attempt_pass = 0
    for feature in attempted:
        first_fail = min(fails.get(feature, ["9999"])) if fails.get(feature) else "9999"
        if passes.get(feature, "9999") < first_fail:
            first_attempt_pass += 1

    durations = []
    for feature, started in starts.items():
        finished = passes.get(feature)
        if finished:
            delta = ms_between(started, finished)
            if delta is not None and delta >= 0:
                durations.append(delta)

    verify_durations = [event.get("duration_ms") for event in by_type.get("verify.run", [])
                        if isinstance(event.get("duration_ms"), int)]
    sessions = len(by_type.get("session.end", []))
    context_events = len(by_type.get("context.warn", [])) + len(by_type.get("context.alert", []))
    alerts = len(by_type.get("context.alert", []))
    metas = failure_meta()
    rule_gaps = sum(1 for meta in metas if meta.get("rule_gap"))
    total_attempts = len(by_type.get("gate.pass", [])) + len(by_type.get("gate.fail", []))
    passing = sum(1 for feature in features if feature.get("status") == "passing")
    regressions = len(by_type.get("gate.regress", []))
    regress_checks = regressions + len(by_type.get("gate.regress_ok", []))

    def ratio(numerator, denominator):
        return round(numerator / denominator, 3) if denominator else None

    metrics = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "history": {"events": len(events), "sessions": sessions},
        "features": {"total": len(features), "passing": passing,
                     "blocked": sum(1 for f in features if f.get("status") == "blocked")},
        "gate": {
            "attempts": total_attempts,
            "attempts_per_feature": ratio(total_attempts, len(attempted)),
            "first_pass_yield": ratio(first_attempt_pass, len(attempted)),
            "regression_rate": ratio(regressions, regress_checks),
        },
        "cycle_time_ms": {"p50": percentile(durations, 0.5), "p95": percentile(durations, 0.95),
                          "samples": len(durations)},
        "sensor": {"verify_p50_ms": percentile(verify_durations, 0.5),
                   "verify_samples": len(verify_durations)},
        "failures": {"logged": len(metas), "rule_gap_rate": ratio(rule_gaps, len(metas)),
                     "by_subsystem": {}},
        "context": {"reported_events": context_events, "alerts": alerts,
                    "alert_rate_per_session": ratio(alerts, sessions),
                    "note": "runtime-reported; absence means not reported, not healthy"},
        "upgrade": {"runs": len(by_type.get("upgrade.run", [])),
                    "merge_conflicts": len(by_type.get("merge.conflict", []))},
    }
    for meta in metas:
        subsystem = meta.get("subsystem") or "unknown"
        metrics["failures"]["by_subsystem"][subsystem] = metrics["failures"]["by_subsystem"].get(subsystem, 0) + 1
    return metrics


def hints(metrics):
    out = []
    gate = metrics["gate"]
    if gate["first_pass_yield"] is not None and gate["first_pass_yield"] < 0.5:
        out.append("first-pass yield below 50%: the features are probably too large, or the rules too vague")
    if gate["regression_rate"] is not None and gate["regression_rate"] > 0.05:
        out.append("regression rate above 5%: run the regression gate before every commit, not only before new work")
    if gate["attempts_per_feature"] is not None and gate["attempts_per_feature"] > 3:
        out.append("more than 3 gate attempts per feature: the maker is guessing; fix the verification command first")
    failures = metrics["failures"]
    if failures["rule_gap_rate"] is not None and failures["rule_gap_rate"] > 0.3:
        out.append("most logged failures are guidance gaps: add a rule instead of retrying")
    if failures["logged"] >= 5:
        out.append("enough failures logged to consider a rule: run the consolidation pass")
    sensor = metrics["sensor"]["verify_p50_ms"]
    if sensor is not None and sensor > 5000:
        out.append("the verification sensor takes over 5s: agents will start skipping it")
    context = metrics["context"]
    if context["alert_rate_per_session"] is not None and context["alert_rate_per_session"] > 0.5:
        out.append("more than half of sessions hit the context alert: the reset policy is working, or the thresholds are late")
    return out


def report(metrics, hints_list):
    lines = [
        "# Metrics",
        "",
        "Generated by ./scripts/metrics.py from .harness/events.jsonl. Do not edit by hand.",
        "",
        "- generated: " + metrics["generated_at"],
        "- events: " + str(metrics["history"]["events"]) + " | sessions: " + str(metrics["history"]["sessions"]),
        "",
        "## Delivery",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        "| features passing / total | " + str(metrics["features"]["passing"]) + " / " + str(metrics["features"]["total"]) + " |",
        "| gate attempts | " + str(metrics["gate"]["attempts"]) + " |",
        "| attempts per feature | " + str(metrics["gate"]["attempts_per_feature"]) + " |",
        "| first-pass yield | " + str(metrics["gate"]["first_pass_yield"]) + " |",
        "| cycle time p50 / p95 (ms) | " + str(metrics["cycle_time_ms"]["p50"]) + " / " + str(metrics["cycle_time_ms"]["p95"]) + " |",
        "| regression rate | " + str(metrics["gate"]["regression_rate"]) + " |",
        "",
        "## Sensor",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        "| verify p50 (ms) | " + str(metrics["sensor"]["verify_p50_ms"]) + " |",
        "| verify samples | " + str(metrics["sensor"]["verify_samples"]) + " |",
        "",
        "## Failures",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        "| logged | " + str(metrics["failures"]["logged"]) + " |",
        "| rule-gap rate | " + str(metrics["failures"]["rule_gap_rate"]) + " |",
        "| by subsystem | " + (json.dumps(metrics["failures"]["by_subsystem"]) if metrics["failures"]["by_subsystem"] else "(none tagged)") + " |",
        "",
        "## Context (runtime-reported, optional)",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        "| reported events | " + str(metrics["context"]["reported_events"]) + " |",
        "| alerts | " + str(metrics["context"]["alerts"]) + " |",
        "| alert rate per session | " + str(metrics["context"]["alert_rate_per_session"]) + " |",
        "",
        "## Upgrade",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        "| runs | " + str(metrics["upgrade"]["runs"]) + " |",
        "| merge conflicts | " + str(metrics["upgrade"]["merge_conflicts"]) + " |",
        "",
        "## Since last run",
        "",
    ]
    changes = metrics.get("trend") or {}
    if changes:
        lines += ["| Metric | Delta |", "| --- | --- |"]
        lines += ["| " + key + " | " + ("+" if isinstance(value, (int, float)) and value > 0 else "") + str(value) + " |"
                  for key, value in sorted(changes.items())]
        lines.append("")
    else:
        lines += ["No previous snapshot, or no change since the last run.", ""]
    lines += [
        "## What to do next",
        "",
    ]
    lines += ["- " + item for item in hints_list] if hints_list else ["- no signal strong enough to act on yet"]
    lines += ["", "Tag failure-log entries with a meta HTML comment (subsystem, rule_gap) to feed attribution.", ""]
    return "\n".join(lines)


def snapshot(metrics):
    return {
        "ts": metrics["generated_at"],
        "features_passing": metrics["features"]["passing"],
        "features_total": metrics["features"]["total"],
        "attempts": metrics["gate"]["attempts"],
        "attempts_per_feature": metrics["gate"]["attempts_per_feature"],
        "first_pass_yield": metrics["gate"]["first_pass_yield"],
        "regression_rate": metrics["gate"]["regression_rate"],
        "cycle_p50_ms": metrics["cycle_time_ms"]["p50"],
        "verify_p50_ms": metrics["sensor"]["verify_p50_ms"],
        "failures_logged": metrics["failures"]["logged"],
        "rule_gap_rate": metrics["failures"]["rule_gap_rate"],
        "context_alerts": metrics["context"]["alerts"],
        "merge_conflicts": metrics["upgrade"]["merge_conflicts"],
    }


def previous_snapshot():
    if not os.path.exists(HISTORY):
        return {}
    last = ""
    with open(HISTORY, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last = line
    try:
        return json.loads(last)
    except json.JSONDecodeError:
        return {}


def trend(current, previous):
    changes = {}
    for key, value in current.items():
        if key == "ts" or key not in previous:
            continue
        before = previous[key]
        if isinstance(value, (int, float)) and isinstance(before, (int, float)):
            delta = round(value - before, 3)
            if delta:
                changes[key] = delta
    return changes


def main():
    parser = argparse.ArgumentParser(prog="metrics.py")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    metrics = compute()
    if args.check and metrics["history"]["events"] == 0:
        print("no events recorded yet; nothing to measure")
        return 1

    hints_list = hints(metrics)
    metrics["hints"] = hints_list
    if args.json:
        print(json.dumps(metrics, indent=2, sort_keys=True))
        return 0

    current = snapshot(metrics)
    metrics["trend"] = trend(current, previous_snapshot())
    with open(HISTORY, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(current, sort_keys=True) + "\n")

    os.makedirs(os.path.dirname(OUT_JSON) or ".", exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w", encoding="utf-8") as handle:
        handle.write(report(metrics, hints_list))

    gate = metrics["gate"]
    print("metrics: " + str(metrics["features"]["passing"]) + "/" + str(metrics["features"]["total"]) +
          " passing | attempts/feature=" + str(gate["attempts_per_feature"]) +
          " | first-pass=" + str(gate["first_pass_yield"]) +
          " | regressions=" + str(gate["regression_rate"]))
    for item in hints_list:
        print("  hint: " + item)
    print("written: .harness/metrics.json, docs/metrics.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())