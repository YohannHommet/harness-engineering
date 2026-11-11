#!/usr/bin/env python3
"""Load and validate provider profiles.

Provider knowledge is data. Nothing about which host reads which file should live
in prose, because prose cannot be validated and cannot be generated from.
"""
import json
import os
import sys

ROOT = os.environ.get("SCAFFOLD_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES = os.path.join(ROOT, "profiles")

REQUIRED = ["id", "display_name", "instructions", "skills_root", "agents_root",
            "agent_formats", "extras", "forbidden", "limits", "docs", "notes"]


def available():
    ids = []
    for name in sorted(os.listdir(PROFILES)):
        if name.endswith(".json"):
            ids.append(name[:-5])
    return ids


def resolve_alias(provider_id):
    for name in available():
        profile = load(name)
        if profile.get("id") == provider_id or provider_id in profile.get("aliases", []):
            return name
    return None


def load(provider_id):
    path = os.path.join(PROFILES, provider_id + ".json")
    if not os.path.exists(path):
        aliased = resolve_alias(provider_id)
        if aliased is None:
            sys.exit("unknown provider '" + provider_id + "'; available: " + ", ".join(available()))
        path = os.path.join(PROFILES, aliased + ".json")
    with open(path, "r", encoding="utf-8") as fh:
        profile = json.load(fh)
    missing = [key for key in REQUIRED if key not in profile]
    if missing:
        sys.exit("profile " + path + " is missing: " + ", ".join(missing))
    return profile


def host_pointer(profile):
    docs = profile["docs"]
    if len(docs) == 1:
        return "Read docs/" + docs[0] + " for the agent contract of " + profile["display_name"] + "."
    return "Read docs/hosts/ for the agent contract of the host you are running on."


def docs_targets(profile):
    return ["docs/" + entry for entry in profile["docs"]]
