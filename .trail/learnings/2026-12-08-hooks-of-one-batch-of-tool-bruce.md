---
title: "Hooks of one batch of tool calls run at the same time, and the shared log is checked loosely when read"
author: Bruce
date: 2026-12-08
branch: harden/2026-12-08-solution-python
id: l-3414ab3b
scope: repo
status: active
src: agent
touches:
  - solution/facts/store.py
  - solution/facts/dispatcher.py
  - tests/test_concurrency.py
  - tests/test_hardening.py
---

## Decided
- Claude Code starts one hook process per tool call, and the calls of a parallel batch run together. Any step that reads the log or a session file and then writes what follows from it must take the checkout lock. Without it six breaching calls all went through as "the first breach", and one allow pass let three to five through.
- The lock is taken only when a call breaks a rule, when allow or block is typed, and around the record of failed checks. A call that breaks nothing reads without it.
- A step that cannot have the lock in four seconds runs anyway: the plugin never stops work.
- Lines of the shared log are checked when read, more loosely than the schema: an unknown field is let through, null stands for a field left out, a known field of the wrong type drops the line, and inside matchers and anchors only the unusable part is dropped.
- Anything from the log that goes to git as an argument must be a commit id, checked on read and again where git is called.

## Tried and ruled out
- Dropping every line that does not fit strictly: a retirement with a null reason was dropped and the fact held again; an unknown key in an anchor hid a teammate's fact.
- Telling a doubled line by its event id: a hand-copied line with an old id was dropped and a doubled line with no id still counted twice. The whole line text is compared instead.
- Running the full schema on read: a newer version's extra field would hide its facts from older installs.

## Watch out
- A test that starts several hook processes must write every process its input before waiting for any: each hook reads stdin to the end first, so feeding them one by one runs them in turn and the race never shows.
- A line with an anchor commit of --output=<file> emptied that file at session start before the check.
- The fold must not copy a fact.added whole: a line could set changed, ended or last_violation and a renderer raised.
- In a shell chain ending in tail, the exit code is tail's: a commit after it went in with a failing test.

In the code: Store.locked, Store.events, taken, is_commit and fold in solution/facts/store.py; the lock is used in solution/facts/dispatcher.py (PreToolUse, PostToolUse) and blocking.typed_phrases; tests in tests/test_concurrency.py and tests/test_hardening.py.
