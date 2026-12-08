- **Their words:**

  > please move the formal verification branch to the main worktree so that I can push it and mention it in the submission. I don't have time to verify the verification (ha-ha)

- **What I did:** I detached the side worktree from the branch (it stays on the same commit, nothing was deleted) and switched this checkout from `main` to `harden/2026-12-08-solution-python`, at `e9c56db`. I did not push, merge or commit anything. I told them the branch holds no formal verification (no TLA+ or Lean model was written), so it should not be called that in the submission.
- **Files changed:** this entry.
- **Where it stands:** done, waiting for them. This checkout is on the branch; `main` is untouched at `59f10d8`. Four work log entries, this one included, are untracked. Pushing is theirs.
