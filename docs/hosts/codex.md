# Host contract: OpenAI Codex CLI

Profile `codex`. Everything here is verified against the Codex documentation; the project-specific
files are generated, so do not hand-edit them.

## What Codex reads

| Path | Notes |
| --- | --- |
| `AGENTS.md` | one file per directory, root to cwd, concatenated broad to specific |
| `.agents/skills/<name>/SKILL.md` | repository skill root, invoked as `$name` |
| `.codex/agents/*.toml` | custom subagents: `name`, `description`, `developer_instructions` |
| `.codex/config.toml` | project config, accepted only when the project is trusted |

## Limits

- `project_doc_max_bytes` is 32 KiB for the **combined** chain. Keep `AGENTS.md` well under it.
- The repository skill catalogue is capped at about 2% of context; every always-on description
  displaces the user's own skills. Keep descriptions short and front-loaded.
- **Project `.codex/` is inert until the project is trusted.** Never put load-bearing policy only
  there: the durable enforcement is `scripts/` and CI.

## Trust

First run in a new clone: approve the project when Codex asks. Until then, `.codex/config.toml`
and any `.codex/agents/` are ignored, while `AGENTS.md` and `.agents/skills` still load.

## Do not add

`CLAUDE.md`, `.claude/`, `GEMINI.md`, or `.agents/workflows/` (deprecated). `scaffold.sh check`
fails if they appear.
