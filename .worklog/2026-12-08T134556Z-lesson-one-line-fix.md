- **Their words:**

  > I tried it, and it fails at 1.2, there is no learning when npm fails

  (answer in the question dialog:)

  > We need a permanent fix, because this will come up in real world usage. 1 is the right solution for this, correct?

- **What I did:** I read the plugin's session data and the session transcript in their TodoMVC project, without changing anything there. The cause: their Claude ran `npm run build` and `npm run build:css` in one shell line, and the plugin booked the whole line as one failure, for the wrong command. I asked how to fix it; they wanted a permanent fix and asked whether option 1 was right, and I said yes. I changed `lessons.py`: a line that holds both commands, with a failure mark and a pass mark after it, is a fail-then-pass with weak evidence, so the form asks; a line that is no such pair books its failure for the first command. I added four tests, one with the very line from their run. 301 tests pass on Python 3.14 and 3.9; `./check` shows no FAIL. I updated the design, the README, step 1.2 of the demo script and the handoff, and saved a Trail learning. I did not see the fix in a live session: Haiku does not chain the commands. I did not commit or push.
- **Files changed:** `solution/facts/lessons.py`, `tests/test_lessons.py`, `docs/DESIGN.md`, `README.md`, `docs/DEMO.md`, `docs/HANDOFF.md`, a new file in `.trail/learnings/`, this entry.
- **Where it stands:** not finished: the fix is built and tested but not committed. Waiting for them: their word to commit, then push, install again and a second dry run of step 1.2.
