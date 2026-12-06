# Build M1: remember and bring back

**Their words:**

> Read docs/HANDOFF.md, then build milestone M1. /grill-me if something is not clear

**What I did:**

- I read the handoff, the design, the roadmap, the M0 code and the probe. I did not start the grilling: nothing was unclear enough to need an answer from them. The choices I made by myself are listed in `docs/HANDOFF.md`.
- I built M1 in `solution/`: the MCP server with `remember`, `list` and `forget`; `typed.py` (what the person typed); `gate.py` (quote check, clear or refused, matcher checks, the note that ties a tool call to its session); `recall.py` (matching, ranking, budget, once per session); `strategies/` with `RulesStrategy`; the dispatcher now handles SessionStart, UserPromptSubmit, PreToolUse and SessionEnd; the launcher starts the server.
- I changed the store: `.facts/` is invisible to git until it holds a fact, and is removed at session end when it holds none.
- I wrote tests for all of it. 125 tests pass on Python 3.14 and 3.9. `./check` shows no FAIL. `trail check` shows no conflict.
- I ran the plugin for real with `claude -p` (Haiku) in a scratch git project, five short sessions. The first run found a fault: a session-id variable in the environment made the secret check refuse every fact. I fixed it and added a test. The second run showed a folder rule saved with keywords only; I added a check for that. After that: both demo sentences were saved, a later session answered with pnpm, who and when, the `api/` rule came up for work in `api/` and not for an edit in `web/`.
- I updated `README.md`, `docs/DESIGN.md`, `docs/ROADMAP.md`, `docs/HANDOFF.md` and added section M1 to `docs/PLAYBOOK.md`.
- I saved one Trail learning about how the server learns the session of a call.
- I did not commit anything.

**Files changed:**

- solution/.mcp.json, solution/run.sh
- solution/facts/server.py, typed.py, gate.py, recall.py, lifetime.py, strategies/__init__.py, strategies/base.py, strategies/rules.py (new)
- solution/facts/dispatcher.py, store.py, render.py, secrets.py
- tests/test_typed.py, test_gate.py, test_recall.py, test_hooks.py (new); tests/test_store.py, tests/test_secrets.py
- README.md, docs/DESIGN.md, docs/ROADMAP.md, docs/HANDOFF.md, docs/PLAYBOOK.md
- .trail/learnings/2026-12-06-the-memory-server-learns-which-session-bruce.md

**Where it stands:** waiting for them. M1 is built and tested, not committed. Its demo needs a person: `docs/PLAYBOOK.md`, section M1, steps 1.1 to 1.5.
