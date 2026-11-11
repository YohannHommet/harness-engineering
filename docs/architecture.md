# Architecture

harness-engineering - a general-purpose repository wired for long-running agent work.

This document describes the template engine itself. A scaffolded project gets its own
`docs/architecture.md` seed with the layer diagram for its stack.

## System in one paragraph

The repository is a generator and a generated instance at the same time. `templates/` holds the
sources, `profiles/` holds the per-provider knowledge as data, `lib/` renders and materialises, and
the repository root is the result of rendering itself. A scaffolded project receives the render
output plus `.harness/manifest.json`, which is what makes upgrade, switch and drift detection
possible.

## Layers

    profiles (data) -> lib/provider -> lib/render -> lib/scaffold -> rendered instance
                                      ^                    |
                                 templates/          .harness/manifest.json

Dependencies point one way. `lib/` never contains provider facts; `profiles/` never contains logic;
`templates/` contains no branching.

| Boundary | Rule | Enforced by |
| --- | --- | --- |
| profile to engine | provider knowledge is data, never code | review plus the profile schema |
| templates to instance | every generated file is recorded with a hash | `./scaffold.sh self --check` in CI |
| instance to provider | no artifact of an unselected provider may exist | `./scripts/check-provider.py` |
| agent to state | feature status is written by the gate, not by an agent | `scripts/state.py` plus `gate.sh pass` |

## Invariants

- The checked-in `AGENTS.md` and `docs/` are exactly what `templates/` renders for provider `all`.
- A scaffolded project contains the artifacts of its provider and nothing from another one.
- Seed files are never overwritten once they exist; managed files are only overwritten when their
  recorded hash still matches.
- `.agents/skills` is flat: one directory per skill, each with a `SKILL.md` whose `name` matches.
- `.agents/rules` files carry snake_case `trigger` frontmatter, because Antigravity silently
  discards rules that do not.

## Data flow

1. `scaffold.sh init` resolves a provider profile and a stack preset.
2. Stack detection reads lockfiles and manifests; a command is only claimed when its evidence exists.
3. Templates render with the answers; unknown placeholders are a hard error, never left behind.
4. Files are written, chmod-ed when executable, and recorded in `.harness/manifest.json`.
5. `check-provider.py`, `audit.sh` and `verify.sh` validate the result in the target project.

## Failure behavior

- A forbidden artifact left by a previous provider makes `check-provider.py` fail; `scaffold.sh
  switch` removes manifest-recorded files and prunes empty directories.
- A locally edited managed file is reported by `scaffold.sh check` and skipped by `upgrade` unless
  `--force` is given.
- A template with an unresolved placeholder fails the render, not the agent's task.
- A deleted seed file is recreated; an edited seed file is never touched.

## Open risks

- Provider documentation is a moving target; `profiles/*.json` is the single place to correct it.
- `all` relies on the providers' file paths being disjoint. A future host that also writes
  `.codex/` or `.agents/hooks.json` would break that assumption and must be added as its own
  profile rather than merged into `all`.
- The prompt-injection surface of a repository that agents read is not solved here; it is bounded
  by the guard and by keeping instructions short and reviewable.
