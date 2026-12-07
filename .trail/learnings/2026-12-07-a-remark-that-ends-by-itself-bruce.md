---
title: "A remark that ends by itself is saved without a form, and a merged branch is recognised by the commit it stood at"
author: Bruce
date: 2026-12-07
branch: main
cost: { minutes: 1, tokens: 2385 }
id: l-3cea9f64
scope: repo
status: active
src: agent
touches:
  - solution/facts/lifetime.py
---

## Decided
- A remark with a temporary word and a lifetime that ends is saved at once, with no form, even without a directive word. It ends by itself, so a wrong save costs little, and a form per such remark would use up the three forms a session may open.
- A temporary word with no stated end gives a session-only fact. A word that opens a condition (until, till, waiting on, while we) needs a stated end: without one the call is refused with a hint; proposed as permanent, the person decides in the form, because "never merge until the checks are green" is a lasting rule.
- A branch counts as merged when its tip is contained in the main line (the branch origin/HEAD points to, main, master, or the branch the fact was saved on). The tip at save time is stored with the fact, so a merge followed by deleting the branch before the next session is still seen.
- A fact is ended only when that is sure. A git failure or timeout, a file too large to read: the fact holds.

## Tried and ruled out
- Checking only whether the branch tip is an ancestor of main: a branch with no commit of its own is an ancestor already, so the rule would end at once. Such a branch is marked and counts only after its tip moved.
- Ending session facts at session end: a resumed session would have lost them.

## Watch out
- A squash merge is invisible to local git. With the branch still present nothing ends and nothing is asked; the person has to say "forget".
- The owner did not confirm these choices one by one; they are listed in the handoff.

In the code: solution/facts/lifetime.py (check, met, sweep), gate.admit, `at` and `new` on until-branch-merged in events.schema.json.
