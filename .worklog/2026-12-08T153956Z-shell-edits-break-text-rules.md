- **Their words:**

  > 2.2 happened, the plugin didn't block the change

  (answer in the question dialog:)

  > Check shell commands too (Recommended)

- **What I did:** I read the transcripts of their two newest sessions and the event log in their TodoMVC project, without changing anything there. The cause: their Claude edited the file with `sed -i` through the shell, and the plugin looked for forbidden text only in the file tools, so neither the reminder (1.5) nor the block (2.2) came. I asked whether to fix this in the plugin; they chose to check shell commands too. I changed `blocking.py`: a shell command that holds the forbidden text in a step that can write, and names a file the rule covers, breaks the rule; looking with `grep` or `cat` does not. I added two tests and changed one that had stated the old limit. All tests pass on Python 3.14 and 3.9, and `./check` shows no FAIL. I ran the real hook on a copy of their facts in the scratch folder: the first `sed -i` call got the reminder, the second was denied, a `grep` passed. I updated the design, the README, the demo script and the handoff, and saved a Trail learning. I did not see it in a live session. I did not commit or push.
- **Files changed:** `solution/facts/blocking.py`, `tests/test_blocking.py`, `docs/DESIGN.md`, `README.md`, `docs/DEMO.md`, `docs/HANDOFF.md`, a new file in `.trail/learnings/`, this entry.
- **Where it stands:** not finished: built and tested, not committed. Waiting for them: their word to commit, then push, install again and a third dry run. The earlier script changes (1.4, 2.1) are in the same uncommitted state.
