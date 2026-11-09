# Glossary: failure taxonomy

Naming a failure is the first step to building the check that prevents it. Use these terms in
`docs/failure-log.md` and in reviews so the vocabulary stays shared.

## Failures of the harness

- **Verification gap** - the agent says done and nothing can contradict it. The most common
  failure mode, and the one this template attacks hardest.
- **Capability gap** - the task genuinely exceeds the model or the tools. Not a harness bug;
  do not "fix" it with more instructions.
- **Harness-induced failure** - the model would have succeeded with better context, a check, or
  a smaller scope. The default assumption when something fails.
- **Diagnostic loop** - the agent retries the same failed action with increasing insistence.
- **Definition-of-done vacuum** - no explicit bar, so the agent invents one that it can meet.
- **Context anxiety** - near the end of a long session the agent rushes, skips verification and
  starts summarizing instead of finishing.
- **Cold-start confusion** - a new session spends its first third rediscovering setup and status.
- **Scope sprawl** - several features started, none finished.
- **Premature completion** - code written, no runnable proof, marked complete.
- **Handoff failure** - the next session cannot tell what is verified, broken or next.

## Failures of the reasoning loop

- **Upward blindness** - a node optimizing its local task cannot ask whether the whole system is
  coherent. The reason graphs exist.
- **Goodhart drift** - the agent optimizes the measurable check instead of the intended behavior;
  usually caused by a check that is cheaper to game than to satisfy.
- **Self-grading** - the reviewer shares the author's context, so it approves the author's intent.
- **Silent divergence** - two definitions of done (docs versus tests) drift apart until neither
  is trusted.

## Healthy signals

- A fresh session answers: what is this, how to start, how to verify, what is unfinished, what is
  next - from repository artifacts alone.
- Every claim of completion carries a command, an exit code and a commit.
- The failure log grows and the same failure does not appear twice.
