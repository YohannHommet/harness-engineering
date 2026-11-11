# Clean State Checklist

Run before ending a session. Every unchecked box is a debt the next session pays.

- [ ] `./init.sh` still succeeds from a clean shell.
- [ ] `./scripts/verify.sh` still succeeds.
- [ ] `./scripts/gate.sh check` passes (no feature claims passing without evidence).
- [ ] `.harness/progress.md` reflects what actually happened, including failures.
- [ ] `.harness/features.json` has at most one `in_progress` feature and no false `passing`.
- [ ] `.harness/handoff.md` is updated if the feature is not passing.
- [ ] No half-finished step, debug print, or scratch script is left undocumented.
- [ ] No secrets, tokens, or credentials in the working tree.
- [ ] Working tree is committed or explicitly listed as intentionally dirty.
- [ ] A fresh session could continue without asking a question.
