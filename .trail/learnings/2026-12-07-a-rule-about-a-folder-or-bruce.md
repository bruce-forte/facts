---
title: "A rule about a folder or file is tied to it: a git rename is followed, and when the code is gone the person is asked in a form"
author: Bruce
date: 2026-12-07
branch: main
cost: { minutes: 16, tokens: 373428 }
id: l-25942c72
scope: repo
status: active
src: agent
touches:
  - solution/facts/anchors.py
  - tests/test_anchors.py
  - docs/PLAYBOOK.md
  - solution/facts/store.py
  - solution/facts/server.py
  - docs/DESIGN.md
  - solution/facts/lifetime.py
  - solution/facts/dispatcher.py
  - solution/facts/gate.py
---

## Decided
The owner decided three things on 2026-12-07, one question at a time:
- Every plain folder or file a fact applies to is watched by itself; Claude may add more places, with a name inside a file. Globs are never judged.
- When the code is gone, Claude is told at session start to open the plugin's form (once per day and fact), and the person also sees a line. The person does not have to type the review command first.
- The form's answers: update (new wording and, if given, the new place), retire, keep (the fact holds and is no longer tied to what is gone). Decline and Escape leave the flag.

Chosen while building: a rename is looked for between the commit the fact was saved at and the working tree, not the last commit, so a staged `git mv` counts before it is committed. A folder is followed only when every renamed file under it went the same way.

## Tried and ruled out
Treating "the path exists" as "the folder is there": after `git mv` of each file the empty folder stays behind, git does not know it, and the fact was neither followed nor flagged. A folder with no file in it now counts as gone.
Looking a moved anchor up by its current path: the diff starts at the old commit and knows the path only by its first name, so a second move was missed. The first name is kept beside the anchor in the folded state.

## Watch out
A followed rename moves where the rule applies but not its sentence, which may still name the old folder.
Switching to a branch without the file flags the fact and switching back clears it; each writes a line to the shared log.
A plain `mv` with nothing staged is not followed: the fact is flagged and the form's "Now at" field is for that.

In the code: solution/facts/anchors.py (make, gone, follow, sweep, look), `_move` in solution/facts/store.py, `_ask_stale` and `_settle_stale` in solution/facts/server.py, tests/test_anchors.py, docs/DESIGN.md "Staleness".
