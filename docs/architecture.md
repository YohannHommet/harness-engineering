# Architecture

harness-engineering - a standards-based scaffold for long-running agent work.

This document describes the template engine itself. A scaffolded project gets its own
`docs/architecture.md` seed with the layer diagram for its stack.

## System in one paragraph

The repository is a generator and a generated instance at the same time. `templates/` holds the
sources, `lib/` renders and materialises, `.agents/` and `scripts/` are the portable capability
and enforcement layers, and the repository root is the result of rendering itself. A scaffolded
project receives the render output plus `.harness/manifest.json`, which is what makes upgrade and
drift detection possible.

## Layers

    templates (sources) -> lib/render -> lib/scaffold -> rendered instance
                                       |
                              .harness/manifest.json

Dependencies point one way. `lib/` contains no product knowledge; `templates/` contains no logic;
`scripts/` never imports from `templates/`.

| Boundary | Rule | Enforced by |
| --- | --- | --- |
| templates to instance | every generated file is recorded with a hash | `./scaffold.sh self --check` in CI |
| conventions to tree | AGENTS.md and .agents rules hold | `./scripts/check-layout.py` |
| agent to state | feature status is written by the gate, not by an agent | `scripts/state.py` plus `gate.sh pass` |
| harness to runtime | the runtime calls scripts; no runtime config is shipped | `docs/agent-integration.md` |

## Invariants

- The checked-in `AGENTS.md` and managed `docs/` are exactly what `templates/` renders.
- A scaffolded project contains the portable layout and no host-specific artifact.
- Seed files are never overwritten once they exist; managed files are only overwritten when their
  recorded hash still matches.
- `.agents/skills` is flat: one directory per skill, each with a `SKILL.md` whose `name` matches.
- Every rule carries a `description` and snake_case frontmatter keys.

## Data flow

1. `scaffold.sh init` resolves the stack preset (explicit or detected).
2. Commands are only claimed when their evidence exists, so a fresh project never gets a failing
   guess.
3. Templates render with the answers; unknown placeholders are a hard error, never left behind.
4. Files are written, chmod-ed when executable, and recorded in `.harness/manifest.json`.
5. `check-layout.py`, `audit.sh` and `verify.sh` validate the result in the target project.

## Failure behavior

- A template with an unresolved placeholder fails the render, not the agent's task.
- A locally edited managed file is reported by `scaffold.sh check` and skipped by `upgrade` unless
  `--force` is given.
- A deleted seed file is recreated; an edited seed file is never touched.
- A missing or oversized instruction file, a nested skill, or a rule without a description fails
  `check-layout.py`.

## Open risks

- The conventions are young; `templates/` is the single place to adapt when they change.
- Instruction budgets are heuristics. `scripts/budget.py` and `scripts/sense.sh` measure them so a
  project can adjust with evidence instead of taste.
- Prompt-injection surface is bounded by the guard and by keeping instructions short and
  reviewable; it is not solved here.
