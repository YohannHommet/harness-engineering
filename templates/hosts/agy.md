# Host contract: Google Antigravity (agy)

Profile `agy`. Antigravity has the most complete native `.agents/` support of any host here, and
the strictest silent-failure modes.

## What Antigravity reads

| Path | Notes |
| --- | --- |
| `AGENTS.md` | loaded as a workspace rule; do not also add `GEMINI.md` (both would load) |
| `.agents/rules/*.md` | one-level scan, no subfolders; **frontmatter is mandatory** |
| `.agents/skills/<name>/SKILL.md` | skills; also the replacement for deprecated workflows |
| `.agents/agents/<name>.md` | project custom agents, selectable with `--agent` |
| `.agents/hooks.json` | workspace hooks |

## Rule frontmatter

Rules without valid frontmatter are **silently discarded** - the file looks present and does
nothing. The schema:

    ---
    trigger: model_decision   # always_on | model_decision | glob | manual
    description: When to apply this rule.
    ---

Use snake_case keys only. `./scripts/check-rules.py` validates this on every verify.

## Limits

- 24,000 bytes per rule file; content beyond that is cut silently.
- About 20k tokens of always-on rules total.
- Scan depth is one level: rules and skills must be flat under their roots.

## Do not add

`CLAUDE.md`, `.claude/`, `.codex/`, `GEMINI.md`, or `.agents/workflows/` (deprecated in favour of
skills). `scaffold.sh check` fails if they appear.
