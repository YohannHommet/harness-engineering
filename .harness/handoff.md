# Session Handoff

Rewrite this file at the end of every session that ends before the feature is passing.
Keep it under 80 lines. It is a transfer document, not a transcript: reference files by path,
never paste code or diffs.

## Verified Now

- What is working:
- What verification actually ran (command + exit):

## Changed This Session

- Code or behavior added:
- Harness or infrastructure changes:

## Broken Or Unverified

- Known defect:
- Unverified path:
- Risk for the next session:

## Next Best Step

- Feature id and title:
- Why it is next:
- What counts as passing (the exact command):
- Scope lock: what must NOT change during that step:

## Commands

- Startup: `./init.sh`
- Verification: `./scripts/verify.sh`
- Focused debug command:
