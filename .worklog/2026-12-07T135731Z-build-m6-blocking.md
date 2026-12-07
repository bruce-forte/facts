# M6 built: from reminder to block

- **Their words:**
  - "Read docs/HANDOFF.md, then build milestone M6. /grill-me if something is not clear"
  - Answers in the question dialog, one question at a time: "Explicit forbid (Recommended)"; "Never, remind only (Recommended)"; "Shared log, as designed (Recommended)"; "Typed phrase `block <id>` (Recommended)"; "Yes, build it (Recommended)".

- **What I did:**
  - I read the handoff, the roadmap, the design and the plugin code, then loaded the grilling skill and asked five questions, one at a time. They chose the recommended answer each time.
  - I built M6: a new `blocking.py`, the `forbid_commands` matcher in the event schema, the checks on what a rule may forbid in the gate, `enforce` in the rules strategy, the deny on PreToolUse and the `allow <id>` / `block <id>` phrases on UserPromptSubmit, the two matchers in the `remember` schema, a guard in `forget` for a rule that blocks, and the notice and FACTS.md wording.
  - I wrote `tests/test_blocking.py` and changed one line of `tests/test_gate.py`. 266 tests pass on Python 3.14 and 3.9. `./check` shows no FAIL.
  - I tried it with `claude -p` (Haiku) in a scratch project, four runs: the rule was saved with `npm` forbidden, the first `npm --version` went through with a reminder, the second was stopped, and the allow phrase let one call through.
  - I updated README, DESIGN, ROADMAP, PLAYBOOK (new section M6) and HANDOFF (now points to M7), and saved one trail learning. `trail check` reported no conflicts.
  - No helper agent was used. Nothing was committed.

- **Files changed:**
  - solution/facts/blocking.py (new), dispatcher.py, gate.py, render.py, server.py, store.py, schema/events.schema.json, strategies/base.py, strategies/rules.py
  - tests/test_blocking.py (new), tests/test_gate.py
  - README.md, docs/DESIGN.md, docs/ROADMAP.md, docs/PLAYBOOK.md, docs/HANDOFF.md
  - .trail/learnings/ (one new learning)

- **Where it stands:** not finished. M6 is built and tested, but its demo (PLAYBOOK section M6) needs a person and has not been run, and nothing is committed. Waiting for them to run the demo and to say whether to commit.
