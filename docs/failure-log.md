# Failure log

Append-only. One entry per agent failure, written while it is fresh. The purpose is attribution:
which subsystem allowed this failure to escape? The answer decides whether you patch a rule, add
a check, tighten a type, or change a tool - never "prompt harder".

Do not delete entries. A failure that disappears from the log reappears in production.

## Template

```
### YYYY-MM-DD - one line summary

- **What happened:** observable behavior, not blame.
- **Expected:** what should have happened.
- **Subsystem:** instructions / tools / environment / state / feedback.
- **Root cause:** the specific missing or wrong thing.
- **Fix:** the permanent change (rule, check, type, tool, scope).
- **Verified:** how you proved the fix works (re-ran the case, new test, gate change).
```

## Entries

<!-- Append below this line, newest last. -->
### 2026-11-30 - Editing .harness/config.json was reported as managed drift

<!-- meta: {"date": "2026-11-30", "subsystem": "state", "rule_gap": true, "rule": "40-sessions.md"} -->

- **What happened:** a scaffolded project was told to set `commands.test`; after the edit,
  `scaffold.sh check --strict` failed with "locally modified managed file: .harness/config.json".
- **Expected:** a file the scaffold instructs the user to edit is user-owned.
- **Subsystem:** state lifecycle.
- **Root cause:** `config.json`, `budget.json` and `arch-rules.json` were classed `managed`, so any
  legitimate edit was indistinguishable from corruption.
- **Fix:** reclassified to `seed`; `check` no longer reports them, `upgrade` never overwrites them.
- **Verified:** self-test "config.json, budget.json and arch-rules.json are user-owned (no drift)".

### 2026-11-30 - Completion evidence pointed at the parent commit

<!-- meta: {"date": "2026-11-30", "subsystem": "feedback", "rule_gap": true, "rule": "00-verification.md"} -->

- **What happened:** `gate.sh pass F-001` recorded commit `1d992ce`, which was the scaffold commit,
  not the code being verified; the implementation was still uncommitted.
- **Expected:** the evidence should say which tree it actually verified.
- **Subsystem:** feedback.
- **Root cause:** the gate runs before the commit by design, and the note field did not record that.
- **Fix:** the evidence note now states that the tree was dirty at capture, or that the repository is
  not a git repository.
- **Verified:** self-test "gate records that the verified tree was uncommitted".

### 2026-11-30 - Closeout accepted an empty progress entry as an update

<!-- meta: {"date": "2026-11-30", "subsystem": "feedback", "rule_gap": true, "rule": "00-verification.md"} -->

- **What happened:** on a fresh scaffold, `closeout.sh` reported "progress.md has an entry from
  today" although the Session 001 block was the untouched placeholder.
- **Expected:** an entry counts only when Completed or Verification run has content.
- **Subsystem:** feedback.
- **Root cause:** the check only grepped for today's date.
- **Fix:** the last session block must contain a non-empty Completed or Verification run line.
- **Verified:** self-test "closeout rejects a placeholder progress entry".

### 2026-11-30 - A fresh scaffold failed check --strict with no explanation

<!-- meta: {"date": "2026-11-30", "subsystem": "instructions", "rule_gap": false} -->

- **What happened:** `scaffold.sh init` exited successfully, then `check --strict` listed five
  `[NEEDS CLARIFICATION]` markers from `docs/architecture.md` with no hint that this was expected.
- **Subsystem:** instructions.
- **Fix:** `init` now prints the marker count, the file, and the fact that strict check stays red
  until they are resolved; the runbook documents strictness as a post-bootstrap gate.
- **Verified:** `scaffold.sh init` output on a throwaway project.

### 2026-11-30 - Stack detection only runs at init

<!-- meta: {"date": "2026-11-30", "subsystem": "environment", "rule_gap": false} -->

- **What happened:** a Python project scaffolded before `tests/` existed kept `commands.test` empty;
  the harness had to be told the command after the first commit.
- **Expected:** this is the intended design (a command is claimed only when its evidence exists).
- **Subsystem:** environment.
- **Disposition:** documented, not fixed. Commands are a seed file now, so editing them is safe.

### 2026-11-30 - Consolidation reported a gitignored path as a stale decision

<!-- meta: {"date": "2026-11-30", "subsystem": "feedback", "rule_gap": false} -->

- **What happened:** on a fresh public clone, the consolidation pass proposed superseding D-014
  because it references `.harness/baseline/`, a directory that is gitignored and therefore absent
  from a clone.
- **Expected:** a path that is local by design is not a stale pointer.
- **Subsystem:** feedback.
- **Root cause:** the stale-decision heuristic only checked filesystem existence.
- **Fix:** paths matching known local prefixes, or ignored by `git check-ignore`, are skipped.
- **Verified:** self-test "gitignored paths are not reported as stale decisions"; the clone no longer
  produces the proposal.

