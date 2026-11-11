# Standards

This repository follows published conventions rather than vendor-specific configuration. The table
says which standard applies where, and whether a machine checks it or a reviewer does.

| Standard | Applies to | Checked by |
| --- | --- | --- |
| **AGENTS.md** (agents.md) | `AGENTS.md` | `scripts/audit.sh`, `scripts/check-layout.py`, `scripts/budget.py` |
| **Agent Skills** (SKILL.md) | `.agents/skills/<name>/SKILL.md` | `scripts/check-layout.py` (flat, name matches folder, description budget) |
| **JSON Schema** draft-07 | `.harness/features.schema.json` | `scripts/state.py validate` |
| **Semantic Versioning** | `template_version` in `.harness/manifest.json`, CHANGELOG | `scaffold.sh status`, review |
| **Keep a Changelog** | `CHANGELOG.md` | review |
| **Conventional Commits** | commit messages | review, and the closeout checklist |
| **EditorConfig** | `.editorconfig` | editors, CI review |
| **GitHub Actions** | `.github/workflows/harness.yml` | CI itself |
| **Spec-driven development** | `docs/product-specs/` -> `docs/exec-plans/` -> `.harness/features.json` | the gate: a feature without a verification cannot pass |

## How the standards are enforced

Mechanical, so a violation fails a build:

- instruction file exists, is under budget, and has no dead pointers;
- every skill is flat, named consistently, and under the description budget;
- every rule has a description and snake_case keys;
- feature state validates against the schema, with one active feature and evidence before passing;
- architecture invariants in `.harness/arch-rules.json` hold;
- the scaffolded instance matches its templates (`scaffold.sh self --check`).

Review, because they are judgment:

- commit message quality, beyond the Conventional Commits prefix;
- whether a changelog entry describes user-visible change;
- whether a spec is specific enough to verify.

## Versioning a scaffolded project

The harness itself is versioned by the template (`3.0.0` today). A project records the version it
was scaffolded from in `.harness/manifest.json`; `scaffold.sh upgrade` moves it forward and skips
files the user edited. The project's own product version is its business, not the harness's.
