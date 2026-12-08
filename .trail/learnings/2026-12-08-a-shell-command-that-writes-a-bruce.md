---
title: "A shell command that writes a forbidden text breaks the rule, like an edit does"
author: Bruce
date: 2026-12-08
branch: main
cost: { minutes: 6, tokens: 34235 }
id: l-d7399b92
scope: repo
status: active
src: agent
touches:
  - ".worklog/2026-12-08T134556Z-lesson-one-line-fix.md"
  - ".worklog/2026-12-08T134659Z-commit-lesson-fix.md"
  - README.md
  - docs/DEMO.md
  - docs/DESIGN.md
  - docs/HANDOFF.md
  - solution/facts/lessons.py
  - tests/test_lessons.py
  - solution/facts/blocking.py
  - tests/test_blocking.py
---

## Decided
Forbidden text is now also looked for in Bash commands. A command breaks a text rule when the text stands in a step of the line that can write, and, for a rule tied to files, the command names a file the rule covers. Same ladder as for edits: reminder once, then stopped. The owner chose this over rewording the demo, because their model edits through the shell by habit and the block never fired.

## Tried and ruled out
- Checking only the file tools (the M6 choice): larger models edit with sed or a short script, so a text rule was never seen as broken.
- Counting every command that holds the text: looking for it (grep) would be stopped, and Claude does that right after being reminded of the rule.
- Also comparing the file before and after each shell call: offered, not taken; more code and it cannot stop the call that did it.

## Watch out
- The command is judged by its text, not by what it does. A script that only mentions the text is stopped (the person's allow lifts it); a script that builds the text from pieces is not seen.
- This errs towards stopping, unlike staleness, which errs towards not flagging.
- A pipeline is one step, so printf piped into tee counts; redirections are looked for outside quotes, so a ">" inside a grep pattern is no write.

In the code: solution/facts/blocking.py (_shell_breach, _writes, _READS, what); tests/test_blocking.py; docs/DESIGN.md, `forbid` under "Matchers". Seen: `sed -i '20s|<footer …>|<footer … style="font-size: 14px">|' src/views.tsx`.
