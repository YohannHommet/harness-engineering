# Failure log

Append-only. One entry per agent failure, written while it is fresh. The purpose is attribution:
which subsystem allowed this failure to escape? The answer decides whether you patch a rule, add
a check, tighten a type, or change a tool - never "prompt harder".

Do not delete entries. A failure that disappears from the log reappears in production.

## Template

```
### YYYY-MM-DD - one line summary

- **What happened:** observable behavior, not blame.
- **Expected:** what should have happened.
- **Subsystem:** instructions / tools / environment / state / feedback.
- **Root cause:** the specific missing or wrong thing.
- **Fix:** the permanent change (rule, check, type, tool, scope).
- **Verified:** how you proved the fix works (re-ran the case, new test, gate change).
- **Meta:** add one machine-readable line so metrics and the consolidation pass can count it:

  <!-- meta: {"date": "YYYY-MM-DD", "subsystem": "instructions|tools|environment|state|feedback", "rule_gap": true, "rule": "00-verification.md"} -->
```

## Entries

<!-- Append below this line, newest last. -->