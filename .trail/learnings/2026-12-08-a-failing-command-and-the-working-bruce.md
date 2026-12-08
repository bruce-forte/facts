---
title: "A failing command and the working one run in a single shell line still count as a lesson, and the person is asked"
author: Bruce
date: 2026-12-08
branch: main
cost: { minutes: 63, tokens: 444316 }
id: l-ec9643c1
scope: repo
status: active
src: agent
touches:
  - ".worklog/2026-12-08T121146Z-commit-m8-demo-script-draft.md"
  - ".worklog/2026-12-08T121801Z-why-no-grilling.md"
  - ".worklog/2026-12-08T122259Z-demo-script-grilled.md"
  - ".worklog/2026-12-08T122614Z-what-is-a-beat.md"
  - ".worklog/2026-12-08T122702Z-beat-to-step-commit-demo.md"
  - docs/DEMO.md
  - docs/HANDOFF.md
  - docs/PLAYBOOK.md
  - docs/ROADMAP.md
  - ".worklog/2026-12-08T105543Z-where-we-stand-mvp-leftovers.md"
---

## Decided
When Claude runs the command that fails and its replacement in one shell call, the plugin now reads that line as fail-then-pass. Only the order of the output proves it, so the evidence is weak: the form asks the person, the lesson is never saved at once. The owner asked for a permanent fix in the plugin, not a reworded demo step, because real sessions do this all the time.

## Tried and ruled out
- Treating it as strong evidence (saved at once): a second command that also failed but printed a word like "ok" or "done" would give a wrong lesson nobody confirmed.
- Changing only the demo script to two prompts: works, but the larger models chain the commands by themselves.

## Watch out
- Before the fix such a line was one failure, booked for the LAST command of the line, which was the one that worked. No lesson ever came, and a later run of the working command looked like a flake.
- A line with failure marks that is no pair is now booked for its FIRST check, so the other command can still pass in a later call.
- Haiku did not show this: it runs the two commands in two calls. The owner's model does not.

In the code: solution/facts/lessons.py (_both_in_one_line, _first_check, observe); tests/test_lessons.py; docs/DESIGN.md "Both in one line". The line seen: `npm run build 2>&1 | tail -5; echo "---"; npm run build:css 2>&1 | tail -3`.
