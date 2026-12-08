# M7: anchors, rename following, the stale form

**Their words:**

> Read docs/HANDOFF.md, then build milestone M7. /grill-me if something is not clear

Answers they picked in the question dialog, one question at a time:

- Anchors: "Paths are anchors (Recommended)"
- Stale form: "Claude opens it (Recommended)"
- Form answers: "As proposed (Recommended)"

**What I did:**

- I read the handoff, roadmap, design and the plugin code, loaded the `grilling` skill, and asked three design questions one by one. They took the recommended answer each time.
- I wrote `solution/facts/anchors.py`: making anchors when a fact is saved, telling when a path or symbol is gone, following a git rename, the sweep at session start, the check before a fact is shown.
- I wired it in: `anchors` on `remember` and in the gate, the sweep and the two notes in the dispatcher, the stale form and `review` with `stale` in the server, the fold moving anchors and `paths` on a rename, `anchors` on `fact.unstale` in the event schema, new lines in `render.py`, the review skill text.
- I wrote `tests/test_anchors.py` (28 tests). `make test` and `make test39`: 294 tests pass on both. `./check`: all PASS. `trail check`: no conflicts.
- I tried it with `claude -p` (Haiku) in a scratch project, three runs: two rules saved with anchors; after `git mv api server/api` the next start followed both; after the file was removed the next start flagged the rule and Claude called `review` with `stale: true`. The form cannot open in such a run, so the form itself was only tested through the test suite.
- I updated `DESIGN.md`, `ROADMAP.md`, `PLAYBOOK.md` (new section M7), `README.md` and rewrote the state and notes of `HANDOFF.md`.
- I saved one Trail learning with `trail note`.
- A guard hook refused one shell command because a document line inside it held the git command for removing untracked files; I made that edit with the file tool instead.
- I did not commit anything. `.trail/hook.cjs` shows as modified in git status; I did not edit it.

**Files changed:**

- solution/facts/anchors.py (new)
- solution/facts/dispatcher.py, gate.py, pending.py, render.py, server.py, store.py
- solution/facts/schema/events.schema.json
- solution/skills/review/SKILL.md
- tests/test_anchors.py (new)
- docs/DESIGN.md, docs/HANDOFF.md, docs/PLAYBOOK.md, docs/ROADMAP.md, README.md
- .trail/learnings/2026-12-07-a-rule-about-a-folder-or-bruce.md (new, written by `trail note`)
- .worklog/2026-12-07T204027Z-m7-anchors-stale-form.md (this entry)

**Where it stands:**

Waiting for them. M7 is built and tested but not committed, and its demo (PLAYBOOK.md, section M7) needs a person: steps 7.3 to 7.6 are the form, which I could not see in a live session.
