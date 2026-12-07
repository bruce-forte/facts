---
title: "A rule blocks only on what the person named as forbidden, never on where it applies"
author: Bruce
date: 2026-12-07
branch: main
cost: { minutes: 1, tokens: 3001 }
id: l-3b39dfdc
scope: repo
status: active
src: agent
touches:
  - docs/DESIGN.md
---

## Decided
- The owner decided on 2026-12-07, one question at a time: a tool call breaks a rule only when it hits something the rule explicitly forbids (a command, or a text written into a file), and each forbidden entry must stand in the person's own quoted words. Where a rule applies (paths, commands, keywords) only brings it up.
- Lessons never block: they are in Claude's words.
- Violations are counted in the shared, committed log, so the second breach in any session or checkout blocks.
- Only the person makes a rule hard from the start, by typing `block <fact id>`; `allow <fact id>` gives one call in this session. Claude can do neither.

## Tried and ruled out
- Counting every hit on a `commands` matcher as a violation: Claude saves "we use pnpm, never npm" with commands [pnpm, npm], so the right command would be blocked on its second run.
- Letting Claude pass `enforcement: block` in `remember`, or a form at save time: the agent must not make a rule mandatory on its own word.

## Watch out
- The typed id also appears in "block f-…", so "the person typed the id" is no proof they asked to forget a rule; the forget guard looks for an ending word instead.
- Two branches that each saw one violation merge into two with no promotion event; the fold treats two violations as promoted.
- Forbidden text written through Bash, and a forbidden command reached through npx or a script, are not seen.

In the code: solution/facts/blocking.py, gate.check_forbid, RulesStrategy.enforce, the PreToolUse and UserPromptSubmit branches of dispatcher.py, tests/test_blocking.py. Design: docs/DESIGN.md "Matchers" and "Blocking".
