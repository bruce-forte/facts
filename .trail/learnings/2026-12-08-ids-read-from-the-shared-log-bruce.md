---
title: "Ids read from the shared log are matched whole, and no lock waits without end"
author: Bruce
date: 2026-12-08
branch: harden/2026-12-08-solution-python
id: l-e0d7e8b5
scope: repo
status: active
src: agent
touches:
  - solution/facts/store.py
  - tests/test_hardening.py
  - tests/test_concurrency.py
---

## Decided
- A value from the log that must have a fixed shape (fact id, commit id, branch name, date) is checked with fullmatch. With match and a pattern ending in $, an id with a trailing newline passed, and gave a rule that blocked and could be neither allowed nor forgotten.
- Every lock wait has a limit: four seconds for the checkout lock, one second for the lock on the log during an append. After that the step runs anyway and, for the checkout lock, a line goes to the error log.
- An anchor path from the log must lie inside the project, and no file is read past the size limit.

## Tried and ruled out
- A plain blocking flock around the append: one stuck process held every writer past the hook's ten seconds, and the memory server with no limit at all.
- Guarding only against two facts that replace each other: three in a circle all vanished. The fold follows the chain.

## Watch out
- A device such as /dev/zero reports size 0, so a size check before reading is not a bound.
- While a holder of the checkout lock is stuck, every Bash and edit PostToolUse waits the four seconds.

In the code: taken, is_commit, _flock, _replaced_through in solution/facts/store.py; typed.inside; anchors._read; tests in tests/test_hardening.py and tests/test_concurrency.py.
