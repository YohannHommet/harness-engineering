# Contributing

This repository is a harness. Changes to it are harness changes, and they follow the same rules the
harness enforces on feature work.

## The contract

1. Pick one feature from `.harness/features.json`, or open one with the spec-to-features procedure.
2. Declare the four-field packet before editing: goal, verification, files, what must not change.
3. Implement the smallest change that produces the declared behaviour.
4. Run `./scripts/verify.sh`. Claim completion only through
   `./scripts/gate.sh pass <id> -- <command>`.
5. Update `.harness/progress.md`; write `.harness/handoff.md` if the session ends mid-feature.
6. Commit with a Conventional Commit message.

## Commit messages

```
<type>(<scope>): <summary in the imperative mood>

<why the change exists, and what was verified>
```

Types in use: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `harness` (changes to the harness
itself, kept separate from feature commits).

## Adding a skill

1. Create `.agents/skills/<kebab-name>/SKILL.md`.
2. Frontmatter: `name` (must equal the folder), `description` under 200 characters, trigger first.
3. Body: when to use it, the procedure, the output format, and the failure modes.
4. Run `./scripts/check-layout.py`. Keep the skill flat: no nested `SKILL.md`.

## Adding a stack preset

1. Add `templates/stacks/<id>.json` with the layer diagram, boundary rows, project rules and
   commands.
2. Commands declare their evidence: a command is only claimed when the evidence exists, so a fresh
   project never gets a failing guess.
3. Try it: `./scaffold.sh init --provider` does not exist; use
   `./scaffold.sh init --target /tmp/try --stack <id>` and run the target's verification.

## Changing the harness

- The checked-in `AGENTS.md` and `docs/` are generated. Edit `templates/`, then run
  `./scaffold.sh self`; CI runs `./scaffold.sh self --check` and fails on drift.
- A new rule must earn its place: if it does not change behaviour, delete it. Length and ambiguity
  are paid on every turn.
- Every new gate needs a self-test that proves it can fail, and every claim of completion needs a
  command that was actually executed.
- A script that writes into the repository (fragments, generated files) must refuse to run inside
  the template repository itself, and must write only under a gitignored path.

## Review checklist

- [ ] `./scripts/verify.sh` is green.
- [ ] `./tests/harness-selftest.sh` passes (template repository only).
- [ ] `./scaffold.sh self --check` passes (template repository only).
- [ ] New behaviour has evidence recorded through the gate.
- [ ] `CHANGELOG.md` has an entry for user-visible change.