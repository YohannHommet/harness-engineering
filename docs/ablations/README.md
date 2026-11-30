# Ablations

Removing a component is the only way to know it earns its place. This directory holds the method and
the generated report.

## What can be measured mechanically

`./scripts/ablation.py` copies the repository, removes one rule from `.agents/rules` (and from
`config.harness.required_rules` and the manifest), then runs `check-layout.py` and `verify.sh` in the
copy.

- **advisory** — the harness still passes without the rule. The rule is guidance for the model, not
  load-bearing machinery. That does **not** mean it is useless; it means its effect cannot be seen
  without an agent.
- **load-bearing** — something fails without it. Understand why before touching the rule.

Current result: every shipped rule is advisory. Enforcement lives in the gate, the audit and the
tests; the rules only tell an agent what to do before it gets there.

## What cannot be measured this way

Whether a rule changes agent behaviour. That needs a live session, the same task with and without the
rule, and a before/after failure log. Until that exists, a rule that has never been cited in a
failure is a **measurement candidate**, not dead weight — which is exactly what the consolidation
pass reports.

## Protocol for a behavioural ablation

1. Pick one rule. Write the task and the acceptance command in advance.
2. Run the task with the rule (record attempts, failures, time).
3. Remove the rule in a branch (`config.harness.required_rules` too), run the same task.
4. Compare the failure log, not the impressions. Two runs are an anecdote; repeat until the result is
   stable.
5. Record the outcome in `.harness/quality.md` and either keep the rule or delete it.

## Report

`docs/ablations/report.md` is generated and gitignored; run `./scripts/ablation.py` to refresh it.
