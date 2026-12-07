---
title: A lesson from a failed check is saved unasked only when the check passed with no file edited in between
author: Bruce
date: 2026-12-07
branch: main
cost: { minutes: 13, tokens: 110121 }
id: l-06f86ec0
scope: repo
status: active
src: agent
touches:
  - solution/facts/lessons.py
  - solution/facts/server.py
  - solution/facts/store.py
---

## Decided
The owner decided on 2026-12-07: when a check fails and then passes with no file edited in between (another command for the same check, or a setup command run first), the evidence is strong and a lesson citing it is saved at once. When files were edited in between it is most often an ordinary bug fix: the evidence is weak, Claude gets one soft nudge, and a lesson citing it opens the form for the person.
Choices made while building: two commands are the same check when they share a task word (test, build, lint, ...), so `npm test` and `make test` match. Evidence stays in the session's local folder and reaches the shared log only when a lesson cites it. The plugin itself adds the lesson's matchers (both commands, the task as a keyword), so "run the tests" recalls it at the prompt, before any command runs.

## Tried and ruled out
Relying on the failure hook alone. In the first live run the model ran `npm test 2>&1 | tail -n 100` and `make test 2>&1; echo "exit: $?"`. Both exit 0, so the failure hook never fired and nothing was recorded.
Treating every fail-then-pass alike, as the design first read: every red-green cycle would let a model save a bug fix as a project lesson with nobody asked.

## Watch out
For a shell line with a pipe, `||` or a command after the check, the exit code is not the check's. The hook reads the output for marks of failure and of passing, without storing it; a pass with no mark of passing is never strong. The marks are a short English list.
An edit made by a shell command is not seen as an edit.

In the code: solution/facts/lessons.py (check_of, observe, _FAILED, _PASSED), gate._cited and the no-quote branch of gate.admit, server._evidence, tests/test_lessons.py.
