- **Their words:** none since my last entry. Two hook notices asked me to save a learning; they are not the person's words.

- **What I did:** I went on with the `/harden` run in the worktree, on the local branch `harden/2026-12-08-solution-python`. Nothing was pushed, merged or committed to `main`.
  - I saved one Trail learning (concurrent hooks need the lock; the shared log is checked loosely when read) and committed it on the branch.
  - The second helper agent finished its read-only review of waves 2 and 3 and of the wave 1 fixes. It found the refactor unchanged in behaviour (it compared old and new code on random runs) and reported seven confirmed faults in the new lock and read code, among them: a fact id ending in a newline gave a rule that blocked and could not be lifted; a lock I had added on the log waited without end; an anchor path outside the project was read without bound.
  - I fixed those in one commit, with a test for each, and checked the tests against 11 planted bugs: 10 were caught, and I wrote down the one that was not and why it is harmless.
  - I updated the logs under `.harden/` and committed them.
  - I did not get a third review of the last fix commit, and I did not run `./check`, `claude plugin validate`, or the plugin in a live Claude Code session.
- **Files changed:** in this checkout only this entry. On the branch: `solution/facts/store.py`, `anchors.py`, `lifetime.py`, `typed.py`; `tests/test_hardening.py`, `tests/test_concurrency.py`, `tests/test_architecture.py`; `.harden/` (four files updated, one new); `.trail/learnings/2026-12-08-hooks-of-one-batch-of-tool-bruce.md` (new).
- **Where it stands:** done, waiting for them. 343 tests pass on the branch on Python 3.14 and 3.9. The branch is theirs to read and merge; the open choices are in `.harden/decisions-and-risks.md` under bucket 3.
