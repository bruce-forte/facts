# Build milestone M0

**Their words:**

> Read docs/HANDOFF.md, check the documentation for consistency, then build milestone M0.

(They interrupted this and sent it again, extended:)

> Read docs/HANDOFF.md, check the documentation for consistency, then build milestone M0. /grill-me if something is not clear

Answers in the question dialog, one question at a time:

- Runtime, Python as in DESIGN.md or shell/awk as in the old Trail learning: "1, and also remember that we can use make to enhance the shell DX" (option 1 was: Python, replace the learning)
- Marketplace owner name: "Bruce Forte (Recommended)"
- Include the four unreviewed schema additions: "Include all four (Recommended)"
- `source` only on fact.added: "Every event, add `system`"

**What I did:**

- I read HANDOFF, INSTRUCTIONS, DESIGN, ROADMAP, IDEAS, the research index, the prototype results and the probe.
- I found these inconsistencies and asked about the four that were decisions: a standing Trail learning said shell/awk only while the design says Python; the marketplace owner was a placeholder; four schema additions were unreviewed; `source` had no true value for events the plugin makes itself.
- I fixed the rest in the docs myself: ROADMAP said eight milestones and seven demos (there are nine and eight); DESIGN said "broken twice" where the second break is blocked; FACTS.md is committed and generated, so it would conflict between branches (now union merge, rebuilt at session start); the lifetime shape, `lesson.evidence` without a fact id and the warning-once mechanism were not written down.
- I built M0 in `solution/`: launcher, dispatcher, store, event schema, secret check, FACTS.md rendering, hook wiring, vendored fastjsonschema 2.21.2 with its licence. I renamed the plugin to `facts` and set the owner.
- I wrote 55 tests, a Makefile and a first root README. Tests pass on Python 3.14 and 3.9.
- I ran the plugin in two headless `claude -p` sessions in a scratch project: all hooks exit 0 with no output; with python3 hidden, SessionStart answers with one warning and the session finishes.
- I saved a Trail learning that replaces the shell-only one, and rewrote the State and Notes sections of HANDOFF.
- I did not commit anything.

**Files changed:**

- .claude-plugin/marketplace.json, solution/.claude-plugin/plugin.json
- solution/run.sh, solution/hooks/hooks.json
- solution/facts/__init__.py, dispatcher.py, store.py, secrets.py, render.py, schema/events.schema.json
- solution/vendor/README.txt, solution/vendor/fastjsonschema/
- tests/helper.py, test_secrets.py, test_schema.py, test_store.py, test_launcher.py, without-python3
- Makefile, README.md
- docs/DESIGN.md, docs/ROADMAP.md, docs/HANDOFF.md
- .trail/learnings/2026-12-06-plugin-code-is-python-3-9-bruce.md

**Where it stands:** waiting for them. M0 is built and `./check` shows no FAIL, but its demo needs a person: whether the warning is visible on screen in an interactive session has not been seen. Nothing is committed.
