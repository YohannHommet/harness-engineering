# Architecture

Replace this with the real architecture of your project. The point is not a diagram; it is a
short, local statement of the boundaries an agent must not cross and the invariants it must
preserve. Keep it under ~150 lines and put module-specific notes next to the module.

## System in one paragraph

What this system does, for whom, and what it explicitly does not do.

## Layers

Dependencies point one way. State the order and the exception:

```
types -> config -> repository -> service -> runtime -> ui
                                    ^
                          providers (single edge)
```

A layer may import only from layers to its left. The provider edge is the one place the outside
world enters; everything above it is testable without it.

## Boundaries

| Boundary | Rule | Enforced by |
| --- | --- | --- |
| UI to service | no direct storage access | `.harness/arch-rules.json` |
| service to provider | interfaces only | review plus arch rules |
| process boundary | typed messages only | shared types module |

Every invariant you can express as a forbidden import or a forbidden path should live in
`.harness/arch-rules.json` rather than in prose. `./scripts/check-arch.py` runs it in the
verification sensor.

```json
{
  "id": "A-001",
  "description": "UI must not import the repository layer",
  "glob": "src/ui/**/*.{ts,tsx}",
  "forbid": ["/repo/"],
  "why": "bypasses the service contract",
  "fix": "call the service instead"
}
```

## Invariants

List the properties that must hold at all times, whatever the feature. Examples: money is stored
in integer minor units; every external call has a timeout; no request path writes to the same
file from two processes.

## Data flow

Where data enters, where it is validated, where it is persisted, and which layer may log it.

## Failure behavior

What happens when a dependency is down, a payload is malformed, or a write is partially applied.
The agent needs this to write error paths that match the system rather than inventing new ones.

## Open risks

Known weak points, with a pointer to the exec plan or decision that tracks them.
