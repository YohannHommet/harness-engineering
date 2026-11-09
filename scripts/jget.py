#!/usr/bin/env python3
"""Read a dotted key out of a JSON file without jq. Prints nothing for null."""
import json
import sys

path, dotted = sys.argv[1], sys.argv[2]
try:
    with open(path, "r", encoding="utf-8") as fh:
        cur = json.load(fh)
except FileNotFoundError:
    sys.exit(0)
except json.JSONDecodeError as error:
    sys.exit("invalid JSON in " + path + ": " + str(error))

for part in [p for p in dotted.split(".") if p]:
    if isinstance(cur, list):
        try:
            cur = cur[int(part)]
        except (ValueError, IndexError):
            sys.exit(0)
    elif isinstance(cur, dict):
        cur = cur.get(part)
    else:
        sys.exit(0)
    if cur is None:
        sys.exit(0)

if isinstance(cur, (dict, list)):
    print(json.dumps(cur))
elif isinstance(cur, bool):
    print("true" if cur else "false")
else:
    print(cur)
