# Independent review — 2026-11-13

- **Scope:** template 3.1.0 as published, re-checked after the 3.2.0 corrections.
- **Method:** every finding below was produced by running a command, not by reading prose. No
  teammate-authored summary was trusted.
- **Reviewer role:** red team on the repository's own claims. Published so an external reviewer can
  re-run the same grid and disagree with evidence.

## The grid

| Axis | Question | 3.1.0 | 3.2.0 |
| --- | --- | --- | --- |
| **Neutrality** | Does the repository ship any vendor configuration? | **FAIL** — `.claude/settings.json` was written into the root by `wiring.sh` | PASS — no runtime file is shipped; fragments are local and gitignored |
| **Enforcement** | Is the 40/55 context policy actually blocking? | **FAIL** — `run.py` called `sense.sh --check`, a flag that did not exist; the command still ran with the context threshold exceeded | PASS — `--check` implemented on the environment contract; `run.py` refuses at the alert |
| **Testability** | Does every gate prove it can fail? | **FAIL** — the two new scripts had no self-test | PASS — the self-test suite, including "guard refuses at the alert" and "self never prunes" |
| **Lifecycle** | Can retired artifacts be removed safely? | **RISK** — prune duplicated and applied to every render, including `self` | PASS — `prune_orphans` is single, upgrade-only, tested both ways |
| **Honesty** | Is the stated version the shipped version? | **FAIL** — "3.2.0 ready" was claimed with `TEMPLATE_VERSION = 3.1.0` and no changelog entry | PASS — version, changelog, manifest and decisions agree |

## Findings

| ID | Severity | Finding | Evidence | Status |
| --- | --- | --- | --- | --- |
| R-01 | critical | Context guard was a no-op | `HARNESS_CONTEXT_USED=600000 run.py -- echo` printed and exited 0 | fixed: `sense.sh --check` + argv-safe `run.py`, exit 2, command not executed |
| R-02 | critical | Vendor artifact written into the repository | `.claude/settings.json` present at the root after a wiring test | fixed: artifact deleted; `wiring.sh --emit` refuses inside the template repo and writes under `.harness/wiring/` |
| R-03 | major | Prune ran on every render, including self | duplicated `planned =` blocks in `materialise` | fixed: `prune_orphans` called only by `upgrade`; test asserts `self` never prunes |
| R-04 | major | New gates untested | no entry in `tests/harness-selftest.sh` | fixed: 11 new checks |
| R-05 | major | Version and changelog disagreed with the work | `TEMPLATE_VERSION` = 3.1.0 after a "3.2.0" claim | fixed: 3.2.0, changelog, manifest, decisions |

## What 3.2.0 changes

- **Environment contract:** `HARNESS_CONTEXT_USED` and `HARNESS_CONTEXT_WINDOW` are the only inputs
  the guard needs. `sense.sh --check` exits 1 at the alert; `run.py` refuses to execute; `closeout
  --hook` counts an alert as a hard problem.
- **Wiring without pollution:** `scripts/wiring.sh` prints the three integration points, and
  `--emit <runtime>` writes a gitignored fragment. It refuses to emit inside the template.
- **Retirement path:** `scaffold.sh upgrade` prunes managed artifacts the new plan no longer
  produces, and never touches seeds, user files, or the template's own instance.

## Residual risks (honest list)

1. **Usage export is the runtime's job.** Without `HARNESS_CONTEXT_USED`, the policy is advisory.
   The repository now says so instead of implying enforcement.
2. **No real dogfooding yet.** Every scaffold so far was a throwaway in a temp directory; no
   project has run a multi-day session against this harness.
3. **Evals are graded, not replayed.** `eval.py --selftest` proves the grader, but no real trace is
   replayed in CI.
4. **Conventions are young.** `templates/` is the single place to adapt when AGENTS.md or the skills
   convention moves.
5. **No sandbox.** Execution isolation belongs to the runtime or the platform.

## Reproduce the review

```bash
./tests/harness-selftest.sh                                  # full suite
HARNESS_CONTEXT_USED=600000 ./scripts/sense.sh --check       # exit 1
HARNESS_CONTEXT_USED=600000 ./scripts/run.py -- echo no      # exit 2, "no" not printed
./scripts/wiring.sh --emit claude-code                       # exit 1 inside the template
./scaffold.sh self --check && ./scripts/audit.sh && ./scripts/verify.sh
```

## What an external reviewer should attack next

- Does the 40/55 policy survive a real long session, or does it fire too late/early for your model?
- Is `AGENTS.md` still sufficient when the agent has no subagent support and no skills loader?
- Does `scaffold.sh upgrade` behave on a project with heavy local edits (three-way conflicts)?
- Are the six rules all load-bearing, or can one be deleted without changing behaviour? (Ablation.)