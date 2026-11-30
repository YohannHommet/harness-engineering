## What changed

<!-- one paragraph, user-visible effect -->

## Verification

```
./scripts/verify.sh
./tests/harness-selftest.sh
```

## Checklist

- [ ] The change is harness work or feature work, not both in one commit.
- [ ] A new gate has a self-test that proves it can fail.
- [ ] No runtime configuration is added to the repository.
- [ ] `CHANGELOG.md` has an entry for user-visible change.
- [ ] `./scaffold.sh self --check` passes (template repository only).
