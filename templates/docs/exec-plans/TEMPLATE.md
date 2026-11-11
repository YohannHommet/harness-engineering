# Exec plan: <short title>

Plans exist so a multi-session effort does not live in a conversation. Create one when the work
needs more than one session, touches more than one subsystem, or carries verification or rollout
risk. When it is done, move the file to `completed/` and never delete it: it is repository
memory.

## Sprint contract

Agree this before code. Both the maker and the checker sign the same document.

- **Scope:** what is in this sprint, in one paragraph.
- **Exclusions:** what is explicitly not in it. The most useful field for an agent.
- **Verification standards:** the commands that decide acceptance, and the threshold for each.
- **Roles:** who makes, who checks, and what the checker must not see.
- **Acceptance criteria:** numbered, each observable, each with its command.

## Plan

- **Why now:** the user-visible problem.
- **Approach:** the smallest design that solves it.
- **Steps:** ordered, each with a completion signal.
- **Risks:** what could invalidate the approach, with the fallback.
- **Rollout:** how it lands and how it is undone.

## Progress log

| Date | Step | Result | Evidence |
| --- | --- | --- | --- |

## Outcome

What shipped, what did not, and what the next plan inherits.
