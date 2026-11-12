# Changelog

All notable changes to this template are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/), and the project adheres to
[Semantic Versioning](https://semver.org/).

## [3.1.0] - 2026-11-13

### Changed

- Context policy: warn at **40%** of the window, alert at **55%**; reset is the default strategy
  and is configurable per project. The absolute token target and the 75% compaction trigger are
  gone.
- The entry file states the threshold and the command, so the rule is actionable in one line.

### Added

- `scripts/resume.sh` generates a paste-ready briefing for a fresh conversation.
- `scripts/sense.sh --used/--window` evaluates usage against the thresholds.

## [3.0.0] - 2026-11-12

### Changed

- The scaffolder is provider-agnostic: `scaffold.sh init --target <dir> --name <name> --stack <id>`.
  There is no `--provider` flag and no provider-specific output.
- The portable contract is now stated once, in `docs/agent-integration.md`: AGENTS.md for
  instructions, `.agents/skills` for procedures, and repository scripts as the only enforcement
  surface.
- `scripts/check-layout.py` replaces the provider contract checker: it validates the instruction
  file, rules, skills, personas and state against the conventions.
- The manifest records the standard and the template version instead of a provider.

### Added

- `docs/standards.md`: which published standards apply where, and whether a machine or a human
  checks each one.
- `CHANGELOG.md` and `CONTRIBUTING.md` in every scaffolded project.
- Conventional Commits in the closeout routine and in the contributing guide.

### Removed

- `profiles/`, `templates/projections/`, `docs/hosts/`, `scripts/check-provider.py`,
  `scripts/check-rules.py` and `.harness/provider.json`.
- All host-specific configuration: hook manifests, profile patches, agent TOML projections.
- No vendor instruction file is shipped or expected.

## [2.0.0] - 2026-11-12

### Added

- Provider-driven scaffolding (`generic`, `codex`, `agy`, `dsh`, `all`), a manifest with file
  classes and hashes, `switch`/`upgrade`/`status`/`check`/`self` commands.
- Ready-to-fill `AGENTS.md` and `docs/architecture.md` templates, stack presets, maker and checker
  personas.

### Removed

- Claude Code support, `CLAUDE.md`, `.claude/` and the generated-adapter model.

## [1.0.0] - 2026-11-10

### Added

- Initial harness: entry router, six rules, five skills, state directory, verification sensor,
  evidence gate, self-audit, context sensor, guard, loop controller, docs, eval grader and a
  self-test suite proving every gate can fail.