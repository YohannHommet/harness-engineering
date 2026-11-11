# Host contract: DeepSeek Harness (dsh)

Profile `dsh`. dsh is plugin-based: it loads instructions and skills natively, but everything
enforcing lives in plugins, so this repository's scripts remain the guarantee.

## What dsh reads

| Path | Notes |
| --- | --- |
| `AGENTS.md` | discovered from the `.git` root down to the working directory, broad to specific |
| `.agents/skills/<name>/SKILL.md` | rank 200; `.dsh/skills` outranks it at 100 |
| `.harness/dsh-profile.patch.yaml` | reference rows to merge into your dsh profile |

## Limits and behaviour

- Instruction chain is bounded at 65,536 bytes; broader files are dropped before the most specific
  file is truncated. Identical content is deduplicated by digest.
- Nested leaf instructions load only after a structured read/write/edit touches that directory; a
  shell `cd` does not trigger discovery.
- Skills are discovered at known roots; nested `**/SKILL.md` is not discovered.

## Enforcement

dsh does not run repository scripts on its own. Mount the guard as a `tools/pre-execute` listener
and the closeout as an `agent/turn-stopping` listener if you want the gates to bind inside dsh;
otherwise they bind in CI. See the patch file for the rows.

## Do not add

`CLAUDE.md` (not needed; dsh reads it but there is no second body here), `.claude/`, `.codex/`,
`GEMINI.md`, or `.agents/workflows/`.
