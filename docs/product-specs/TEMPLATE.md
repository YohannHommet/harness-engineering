# Product spec: <feature area>

Write specs for the agent, not for a meeting. Every acceptance criterion must be observable by a
command or a user action, otherwise it cannot be verified and will be graded on vibes.

## Goal

One paragraph. What the user can do afterwards that they could not do before.

## Entry conditions

What must already be true: data exists, a service is running, an account is seeded.

## User flow

The happy path, numbered, from the user's first action to the visible result.

## Acceptance criteria

| # | Criterion | How it is observed | Threshold |
| --- | --- | --- | --- |
| 1 | | command or step | |

## Failure states

What the product does when input is bad, a dependency is down, or the user does something out of
order. Agents skip these unless they are written down.

## Out of scope

What this spec deliberately does not cover, with a pointer to where it will live instead.

## Open questions

Questions that block implementation. Resolve before writing features from this spec.
