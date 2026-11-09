---
name: spec-to-features
description: Use when turning a spec, an issue or a backlog into harness feature entries that a gate can verify.
---

# Spec to features

A feature is a unit of verifiable behavior, not a unit of work. If you cannot state how a third
party would observe that it works, it is not ready to become a feature.

## The split rule

A feature is correctly sized when one of these is true:

- its verification is a single command, or
- its verification is a single observable user action, and
- it can be finished in one session without touching more than a handful of files.

Split when it fails any of those. "Implement authentication" is a project, not a feature.

## What each entry needs

Write directly into `.harness/features.json`. The schema is enforced by
`./scripts/state.py validate`.

```json
{
  "id": "F-042",
  "priority": 10,
  "area": "auth",
  "title": "Reject an expired session token",
  "user_visible_behavior": "A request with an expired token returns 401 and the client shows the sign-in screen.",
  "status": "not_started",
  "depends_on": ["F-040"],
  "scope": ["src/auth/", "tests/auth/"],
  "verification": ["npm test -- tests/auth/expiry.test.ts"],
  "evidence": [],
  "notes": ""
}
```

Rules for the fields agents get wrong:

- **user_visible_behavior**: the observable outcome, not the implementation. If it names a
  function, it is probably wrong.
- **verification**: a command that exists today and fails right now. A step list that a human
  interprets is not verification.
- **scope**: the paths this feature may touch. It is a promise; keep it small.
- **depends_on**: only real dependencies, not narrative ordering. The gate refuses to start a
  feature whose dependencies are not passing.
- **priority**: lower runs first. Dependencies beat priority: a high-priority feature that
  depends on a low-priority one still waits.

## Procedure

1. Read the spec. Write the acceptance criteria as observable statements.
2. For each criterion, ask: what is the cheapest command that proves it? That is the
   verification.
3. Group criteria that share one command and one code area into one feature.
4. Split anything that needs two commands or two unrelated areas.
5. Give every feature an explicit "must not change" note in `notes` when it touches something
   shared.
6. Run `./scripts/state.py validate` and `./scripts/gate.sh check`.

## Anti-patterns

- A feature whose verification is "run the app and look at it". Make it a command, or make the
  observation concrete and scripted.
- A feature with an empty scope. Then everything is in scope and the scope lock means nothing.
- Ten features in progress. The gate will reject it; do not try.
- Verification copied from the previous feature. It proves the wrong thing.
