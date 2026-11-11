# Provider-driven scaffolding (proposal)

- **Status:** Superseded (2026-11-12) by D-010: the provider model itself was removed in template
  3.0.0. This document is kept as the evidence trail for why host-specific configuration does not
  belong in a repository - including the Claude Code findings that first motivated dropping it.
- **Date:** 2026-11-10
- **Supersedes:** the single-install model of `install.sh` and the four-host table in `AGENTS.md`

## Context

The v1 template ships every provider's artifacts at once: a `CLAUDE.md` symlink, a generated
`.claude/` tree, fragments for Codex, Antigravity and dsh, and an `AGENTS.md` that names all
four. For a project that only ever runs one agent, that is noise, and cross-provider mentions are
exactly the context bloat the harness exists to prevent. `install.sh` also copies a finished
repository: it cannot adapt to a stack or a provider, cannot be re-run safely, and cannot upgrade
what it copied. Finally, `AGENTS.md` and `docs/architecture.md` describe *this* template rather
than being documents a new project fills in.

The goal is a scaffolder that, given a provider, emits only that provider's contract, renders
project-specific entry documents, and keeps every generated artifact under a manifest so the
operation is repeatable, switchable and upgradeable.

## Research findings that constrain the design

Measured against the installed hosts on 2026-11-10 and against vendor documentation.

- **Claude Code reads nothing under `.agents/`.** Its own docs list what is not read:
  `AGENTS.local.md`, `AGENTS.override.md`, "or anything under a .agents/ directory".
  The `AGENTS.override.md` string found in the 2.1.220 binary is a shared artifact, not a
  contract, and it is load-bearing only for Codex.
- **Native `AGENTS.md` support in Claude Code requires 2.1.277+**; the installed version is
  2.1.220. Below that gate, only `CLAUDE.md` is read.
- **Shipping both silently disables `AGENTS.md`**: in the default `claude-md-or-agents-md`
  mode, any `CLAUDE.md` in cwd or above suppresses `AGENTS.md` entirely. The selector setting
  is honored only from user, `--settings` or managed settings, never from a project file, so a
  scaffold cannot fix this per project. The portable pattern is a one-line `CLAUDE.md` whose
  body is `@AGENTS.md`.
- **Codex: 32 KiB combined chain** (`project_doc_max_bytes`), one file per directory,
  root to cwd, `AGENTS.override.md` > `AGENTS.md` > `project_doc_fallback_filenames`.
- **Codex repo skills live in `.agents/skills`**, not `.codex/skills`; custom agents live in
  `.codex/agents/*.toml`; project `.codex/` config, hooks and rules are **inert until the
  project is trusted**.
- **Antigravity reads `.agents/{rules,skills,agents}`**, one level deep, no subfolder scan.
  Rules require snake_case frontmatter with `trigger: always_on | model_decision | glob | manual`
  or they are **silently discarded**; 24,000 B per rule file and a ~20k-token always-on budget.
  There is no project permissions file, and `.agents/workflows/` is **deprecated** in favour of
  skills.
- **dsh**: instruction chain is `AGENTS.md` + `CLAUDE.md` + `*.local.md`, broad to specific,
  65,536 B, deduplicating identical content by trimmed SHA-1; skills rank
  `.dsh/skills` (100) > `.agents/skills` (200).
- **`.agents/skills` is the only cross-vendor directory**: Agent Skills' implementor guide calls
  it a widely adopted convention for cross-client sharing, and it is shipped by Zed, Cline,
  Crush and others. `.agents/rules` and `.agents/agents` are real but single-vendor.
- **Every provider skill description is always-on context.** Shipping every variant is not
  neutral; it evicts the user's own skills from the catalogue budget.

## Decision: one canonical body, per-provider projections

    .agents/                     tool-neutral capability layer
      skills/<name>/SKILL.md     codex + agy + dsh read natively; claude needs a mirror
      rules/*.md                 agy native; other hosts read them because AGENTS.md routes to them
      agents/<name>.md           agy native; claude needs .claude/agents, codex .codex/agents/*.toml
    AGENTS.md                    canonical instruction body (<= 32 KiB ceiling, target 6 KiB)
    projections/<provider>/      generated per provider, recorded in the manifest

Per provider, emit only this:

| Concern | claude | codex | agy | dsh |
| --- | --- | --- | --- | --- |
| Instruction body | `AGENTS.md` + `CLAUDE.md` = `@AGENTS.md` | `AGENTS.md` | `AGENTS.md` (never also `GEMINI.md`) | `AGENTS.md` |
| Skills | `.claude/skills/<n>` -> `../../.agents/skills/<n>` | native `.agents/skills` | native `.agents/skills` | native `.agents/skills` |
| Subagents | `.claude/agents/<n>.md` | `.codex/agents/<n>.toml` | `.agents/agents/<n>.md` | docs only |
| Hooks | `.claude/settings.json` | `.codex/hooks.json` (trust-gated) | `.agents/hooks.json` (6 events) | plugin rows in profile |
| Extras | none | `project_doc_max_bytes`, approval policy in `.codex/config.toml` | none (global permissions only) | skill roots already native |
| Forbidden | nothing under `.agents/` | `CLAUDE.md`, `.claude/` | `CLAUDE.md`, `.claude/`, `.codex/`, `GEMINI.md` | `CLAUDE.md`, `.claude/` |

`all` is a curated union: `AGENTS.md` + `CLAUDE.md` import stub + `.claude/` mirrors + the
Codex and Antigravity fragments. The shared `.agents/skills` tree is written once, so providers
do not collide on disk.

## Profiles are data, not prose

`profiles/<id>.json` becomes the only place provider knowledge lives:

    {
      "id": "agy",
      "display_name": "Antigravity",
      "instruction": { "files": ["AGENTS.md"], "claude_md_stub": false },
      "skills":  { "native": ".agents/skills", "mirror": null },
      "agents":  { "native": ".agents/agents", "mirror": null },
      "hooks":   { "emit": ".agents/hooks.json", "install": "project file, 6 events" },
      "settings": [],
      "forbidden": ["CLAUDE.md", "GEMINI.md", ".claude/", ".codex/", ".agents/workflows/"],
      "limits": { "rule_file_bytes": 24000, "instruction_chain_bytes": 65536 },
      "docs": "hosts/agy.md",
      "notes": ["rule frontmatter required; silent discard otherwise", "scan depth 1"]
    }

A `check-provider.py` shipped into every scaffolded project reads the profile recorded in
`.harness/provider.json` and fails if a forbidden artifact exists, a required one is missing, a
mirror target dangles, or another provider is mentioned in `AGENTS.md`/docs.

## The scaffolder

    scaffold.sh init    --provider <p> [--target DIR] [--name N] [--stack S] [--here] [--force]
    scaffold.sh switch  --provider <p> [--target DIR]
    scaffold.sh upgrade [--target DIR] [--from DIR] [--force]
    scaffold.sh check   [--target DIR]        # placeholders + provider contract + drift
    scaffold.sh status  [--json]              # exit 0/1, for CI
    scaffold.sh self    [--check]             # regenerate this repo's own instance
    scaffold.sh list-providers

File classes, recorded in `.harness/manifest.json` with SHA-256 per file:

- **managed** - rendered from `templates/`; upgraded when the hash matches the recorded one,
  otherwise reported and written as `<file>.new`.
- **seed** - created once and never overwritten afterwards (`docs/architecture.md`,
  `.harness/features.json`, `progress.md`); recreated if deleted.
- **user** - never touched (`.harness/decisions.md`, `handoff.md`, `trace/`, filled-in docs).

Design rules borrowed from prior art, not invented:

- Conditional inclusion is by **conditional path selection**, never copy-then-delete: a
  generated tree that lies to a `grep` is worse than no tree.
- `--force` has exactly one meaning: overwrite files whose hash differs.
- `--dry-run` everywhere; `status --json` exits non-zero when the project diverges from the
  manifest, so CI can gate on it.
- A failed run rolls back: render to a temp tree, verify, then move into place.
- Switching providers removes only files this tool recorded as generated for the previous
  provider, then re-renders.
- No template engine. Bash + Python standard library only; Copier's semantics are cheaper to
  reimplement than its Python 3.10/Git/PEP 440 ceremony is to adopt.

## Ready-to-fill documents

- `templates/AGENTS.md.tmpl` - canonical body, `{{project}}`, `{{stack_summary}}`,
  `{{verify_command}}`, `{{start_command}}`, `{{host_pointer}}`; fill markers
  `[NEEDS CLARIFICATION: ...]` for values and `<!-- ACTION REQUIRED: ... -->` for prose;
  the renderer refuses to emit a file that breaks the instruction budget.
- `templates/architecture.md.tmpl` - stack preset fills the layer diagram and one example
  boundary; four `FILL` sections (system, boundaries, invariants, failure behaviour) each with
  a sentence saying what a good answer looks like.
- `templates/harness-briefing.md` - the "why" in under 60 lines: five subsystems, three context
  tiers, the loop, the three cadences, what each gate prevents. Referenced once from AGENTS.md.
- `templates/features.json.tmpl` - three starter features whose verification commands come from
  the stack preset and fail before the work is done.
- `templates/hosts/<provider>.md` - capabilities, limits, how hooks are installed, what the host
  does not read, and the exact file names it expects.

`scaffold.sh check` fails on any surviving `{{`, `[NEEDS CLARIFICATION` or `ACTION REQUIRED`
marker, so a half-filled project cannot pass CI silently.

## Repository layout after the change

    harness-engineering/
    ├── scaffold.sh
    ├── profiles/{claude,codex,agy,dsh,all}.json
    ├── templates/{AGENTS.md.tmpl, architecture.md.tmpl, harness-briefing.md, features.json.tmpl,
    │              hosts/*.md, stacks/{node,python,go,rust}.json, projections/}
    ├── lib/{render.py, scaffold.py, provider.py, manifest.py}
    ├── .agents/{rules,skills,agents}/        shipped capability layer
    ├── scripts/                              shipped harness machinery
    ├── tests/                                includes a per-provider matrix
    ├── docs/                                 shipped, provider-neutral + hosts/<provider>.md generated
    ├── .harness/                             shipped state skeleton (fresh, no history)
    └── AGENTS.md                             generated instance for this repo (dogfood)

The repository remains its own first customer: `./scripts/audit.sh` runs on the template, and
`scaffold.sh self --check` fails CI when the checked-in instance no longer matches
`templates/`.

## Migration plan

1. **P1** - profiles, renderer, `templates/AGENTS.md.tmpl`, `scaffold.sh self`. The repo
   regenerates its own `AGENTS.md`; CI gains the drift check. No user-facing change.
2. **P2** - `init`/`switch`/`status`/`check`, manifest with hashes, `check-provider.py`;
   `install.sh` becomes a deprecation shim for `init`.
3. **P3** - content templates: architecture, features, briefing, hosts, stack presets.
4. **P4** - `upgrade`, rollback, provider-switch selftests, CI matrix.
5. **P5** - README rewritten provider-first; decisions log updated; repo regenerated with
   `--provider all`.

## Decisions requested

1. **Claude projection.** Emit `AGENTS.md` plus a one-line `CLAUDE.md` (`@AGENTS.md`) for
   claude and all providers that include it — recommended, works on 2.1.220 and on 2.1.277+.
   Alternative: CLAUDE.md-only for claude, at the cost of two canonical bodies.
2. **Subagents.** Ship `maker` and `checker` as real subagent definitions under
   `.agents/agents/` with per-provider projections — recommended, because a Claude Code subagent
   runs in an isolated context, which enforces the checker's freshness instead of trusting it.
   Alternative: skills only, no subagent projections.
3. **Repository identity.** Stay self-hosted: one repository that is both the scaffolder and a
   live instance. Alternative: split `template/` payload from the CLI, which costs dogfooding.
4. **Stack presets in v2.0.** node/ts, python, go, rust — recommended; `--stack` auto-detects
   from lockfiles when omitted.
5. **`.agents/agents` scope.** Two personas (maker, checker) plus a template, or template only.
6. **install.sh.** Replace with `scaffold.sh init` and keep a three-line deprecation shim, or
   drop it outright.