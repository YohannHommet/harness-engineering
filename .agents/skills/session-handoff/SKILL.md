---
name: session-handoff
description: Use at the end of a session, before a context reset, or when handing work to another agent or harness, to produce a transfer document.
---

# Session handoff

Convert the session into a document the next agent can act on without this conversation.
The handoff is a transfer, not a summary of feelings: facts, paths, next action, scope lock.

## When to write one

- The feature is not passing and the session is ending.
- The context is near the compaction threshold and continuity matters.
- Another agent, tool or human takes over.

If the feature is passing and state is clean, a full handoff is optional; the progress log entry
and the gate evidence are enough.

## Procedure

1. **Gather facts, not memories.** Run `git status`, `git log --oneline -5`,
   `./scripts/gate.sh check`, `./scripts/status.sh`. The results are the facts.
2. **Separate verified from assumed.** Anything you did not run is a hypothesis, and must be
   labelled as one.
3. **Write `.harness/handoff.md`** using the sections already in the file: verified now, changed
   this session, broken or unverified, next best step (with the scope lock), commands.
4. **Update `.harness/progress.md`**: append a Session NNN entry; rewrite the Current Verified
   State block. Include failures, not only wins.
5. **Leave feature state truthful.** No false `passing`, at most one `in_progress`.
6. **Run `./scripts/closeout.sh`** and clear every hard problem.
7. **Commit** safe work, or list exactly why the tree is dirty.

## Writing rules

- Reference files by path; never paste code or diffs.
- Under 80 lines. A handoff nobody reads is a handoff that does not exist.
- No secrets, tokens, credentials, or personal data.
- The next best step must name one feature, one command and one scope lock.
- Say what you did not do, and why. Omissions are the expensive part.

## Failure modes

- "Everything works" with no commands: the next session re-runs everything.
- A to-do list with no ordering: the next session picks wrong.
- A summary of the conversation instead of the repository state.
- A handoff so long it exceeds the context it was meant to protect.
