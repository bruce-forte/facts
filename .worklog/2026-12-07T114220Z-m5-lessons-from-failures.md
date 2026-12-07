# M5: lessons from failures

- **Their words:**

  > Read docs/HANDOFF.md, then build milestone M5. /grill-me if something is not clear

  In the question dialog they chose "Form, soft nudge (Recommended)" for the question on what to do when the same command passes after only code edits.

- **What I did:**
  - I read `docs/HANDOFF.md`, `docs/ROADMAP.md`, `docs/DESIGN.md` and the plugin's code.
  - I loaded the `grilling` skill and asked one question through the question dialog (strong and weak evidence). They took the recommended answer.
  - I wrote `solution/facts/lessons.py` and wired it into the dispatcher, the gate, the server, the notice and the pending fields; I put a `matcher` on the two PostToolUse hooks.
  - I wrote `tests/test_lessons.py`. 245 tests pass on Python 3.14 and on 3.9; `./check` shows no FAIL.
  - I tried it with `claude -p` (Haiku) in a scratch project. The first run recorded nothing, because Claude hid the exit codes behind a pipe and an `echo`; I made the hook read the output for such lines. After that the lesson was saved, and a second run started with `make test`.
  - I updated `README.md`, `docs/DESIGN.md`, `docs/ROADMAP.md`, `docs/PLAYBOOK.md` (new M5 section) and `docs/HANDOFF.md`.
  - I ran `trail check` (no conflicts) and saved one Trail learning with `trail note`.
  - No helper agent was used. Nothing was committed.

- **Files changed:**
  - `solution/facts/lessons.py` (new)
  - `solution/facts/dispatcher.py`, `gate.py`, `server.py`, `render.py`, `pending.py`
  - `solution/hooks/hooks.json`
  - `tests/test_lessons.py` (new)
  - `README.md`, `docs/DESIGN.md`, `docs/ROADMAP.md`, `docs/PLAYBOOK.md`, `docs/HANDOFF.md`
  - `.trail/learnings/2026-12-07-a-lesson-from-a-failed-check-bruce.md` (new)

- **Where it stands:** waiting for them. M5 is built and tested, not committed. The demo in the M5 section of the playbook has not been run by a person, and the form for a lesson was never seen in a live session.
