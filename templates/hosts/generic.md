# Host contract: any AGENTS.md-compatible agent

This project is scaffolded for the generic profile: `AGENTS.md` plus `.agents/`, nothing
host-specific. Use this when the agent is unknown, or when several agents are used occasionally.

## What the host reads

| Path | Purpose |
| --- | --- |
| `AGENTS.md` | the instruction body; load it first |
| `.agents/rules/*.md` | scoped rules, read when the task enters that domain |
| `.agents/skills/<name>/SKILL.md` | procedures, invoked by name or by reading them |
| `.agents/agents/*.md` | subagent personas, if the host supports subagents |

## What is not here

No host configuration files, no hooks, no adapter directories. If your agent needs one, add the
profile instead of hand-writing files: `./scaffold.sh switch --provider <id>`.

## Limits to respect

- Keep `AGENTS.md` under 6 KiB. Some hosts cap the combined instruction chain at 32 KiB.
- Every rule file stays under 24 KB.
- Skills are discovered one level deep: `.agents/skills/<name>/SKILL.md` only.
