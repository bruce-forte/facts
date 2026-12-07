---
title: "A changed fact replaces the old one, and the old one comes back when the replacement is forgotten or ends"
author: Bruce
date: 2026-12-07
branch: main
cost: { minutes: 15, tokens: 210667 }
id: l-221a8763
scope: repo
status: active
src: agent
touches:
  - tests/test_replace.py
  - solution/facts/gate.py
  - docs/DESIGN.md
  - try-plugin
---

## Decided
The owner decided four things on 2026-12-07, one question at a time:
- A replacement in the person's own verified words is saved at once, with no form, also without a directive word ("we moved to bun" after "we use pnpm"). It changes something that already was a fact, and the notice names both with an undo.
- When a new fact looks like a current one and Claude did not say that it replaces it, nothing is saved. Claude is shown the look-alikes and has to call again, naming the fact that is replaced or saying it is a separate fact. A miss leaves two lines that contradict; a wrong hit costs one more call, so the check errs towards hits.
- A replacement that ends by itself ("use bun for now") gives the old fact back. While it holds, only it is shown.
- Forgetting a replacement is the undo: the old fact holds again and the answer says so.

## Tried and ruled out
- Saving the new fact first and only reporting look-alikes: if Claude ignores the hint, both lines stay.
- Keeping the old fact replaced for good after a temporary replacement ended: "for now" would silently kill a lasting rule.
- Requiring half the words of the shorter sentence to be shared, and comparing always-on facts only with each other: in a live run Haiku worded the bun fact differently and marked it always-on, and the check missed the pnpm rule.

## Watch out
- Claude tends to answer "separate" for a "for now" remark to protect the lasting rule. It has to be told, in the look-alike answer and in the parameter description, that the old fact returns by itself.
- The server's instructions string is held under 2000 characters by a test. New guidance goes into tool descriptions, refusal hints or the hook's nudge.
- Nothing can stop Claude from calling a real contradiction "separate"; there is no judge model.

In the code: solution/facts/gate.py (alike, admit), store.py (fold), server.py (remember, forget, list history), lifetime.py (sweep), tests/test_replace.py, docs/DESIGN.md "Replacing a fact".
