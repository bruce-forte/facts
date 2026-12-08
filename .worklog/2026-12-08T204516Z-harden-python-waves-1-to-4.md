- **Their words:**

  > /harden the python code in @solution/

  [the command loaded the harden skill's instructions, about 230 lines; they are not the person's words]

- **What I did:** I made a git worktree beside the repo on a new local branch `harden/2026-12-08-solution-python`, from `main` at `59f10d8`, and worked only there. Nothing was pushed, merged or committed to `main`.
  - I read all of `solution/facts/*.py` and ran the tests (303 pass at the start).
  - Wave 1: I reproduced and fixed faults in the store: one odd line in the shared log stopped every hook; a doubled line promoted a rule to blocking; a cut last line swallowed the next event; `GIT_AUTHOR_NAME` in the environment made every event look like a secret; `append` raised after the event was written.
  - Wave 2: I reproduced and fixed races between hook processes of one batch of tool calls (six breaching calls all went through; one `allow` pass let several through; the record of failed checks lost results) with a lock for the checkout.
  - Wave 3: I moved repeated helpers to one place each, split `lessons.observe` into a pure step and its file handling, and split `dispatcher.handle` into one function per event.
  - Wave 4: I added tests that keep the shape of the plugin (imports, the one writer, the owner of each event, schema against code) and a `make test-fast` target.
  - A helper agent reviewed wave 1 read-only and reported 14 findings, one of them a security fault that was there before my change (a log line could pass an option to git and empty a file). I fixed them in a further commit.
  - I made one slip: I committed wave 2 with one new test failing, because my command chain read the exit code of `tail`. The test was wrong, not the code; I corrected it and amended that local commit.
  - A second helper agent is reviewing waves 2 and 3 and the fixes; it has not reported yet.
  - I wrote the run's logs under `.harden/` on the branch.
- **Files changed:** in this checkout only this entry. On the branch, in the worktree: `solution/facts/store.py`, `dispatcher.py`, `blocking.py`, `lessons.py`, `gate.py`, `lifetime.py`, `anchors.py`, `recall.py`, `render.py`, `pending.py`, `server.py`, `typed.py`, `secrets.py`; `tests/test_hardening.py`, `tests/test_concurrency.py`, `tests/test_architecture.py` (new), `tests/test_store.py`, `tests/test_schema.py`, `tests/test_recall.py`; `Makefile`; `.harden/` (new).
- **Where it stands:** not finished. 338 tests pass on the branch. I am waiting for the second review; then I fix what it confirms, update the logs and give the final report.
