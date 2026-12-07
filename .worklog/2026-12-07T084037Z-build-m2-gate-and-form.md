# Build M2: the form, the pending list, review, the nudge

- **Their words:**
  - "Read docs/HANDOFF.md, then build milestone M2. /grill-me if something is not clear"
  - (answer in the question dialog, to "When you state a clear rule with no why, what should happen?") "Can we make this optional? There should be a setting for the plugin that can be used to configure this. By default we should do 1 (Save, don't ask), but it should be an option to set it to 2 or 3 when the plugin is installed. If it is too complex, go with 1."

- **What I did:**
  - I read the handoff, the roadmap, the design, the playbook, the review notes and the plugin code.
  - I asked one question through the question dialog (what to do with a rule that has no reason). I did not load the grilling skill: one point was unclear, the rest the design answered.
  - A helper agent (claude-code-guide) looked up how plugin settings (`userConfig`) work in the Claude Code docs. It also wrote a work-log entry of its own, `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md`, which it should not have; I left it, because entries are never deleted.
  - I built M2 in `solution/`: the tiers `ask`, `pending` and `amend` in the gate, the one-sentence check and the reason check, the elicitation form in the MCP server, the pending and declined lists, the `review` tool and the `/facts:review` skill, the nudge on UserPromptSubmit, the one reminder on Stop, the session-start line about waiting remarks, and the setting `why` (`save`, `ask`, `form`).
  - I changed the event schema: `fact.confirmed` may carry `reason`.
  - I wrote tests. 158 pass on Python 3.14 and on 3.9. `./check` shows no FAIL (one WARN: a work-log entry not committed). `claude plugin validate solution` passes. `trail check` found no conflict.
  - I tried the plugin with `claude -p` and Haiku in a scratch git project: a rule said in passing was saved; a vague remark went to the pending list; a rule never typed was refused; with the setting at `ask` Claude asked why; two rules in one message became two facts. The first run showed that Haiku did not call `remember` for a vague remark, so I added softer wording to the nudge.
  - I did not see the form on screen: a run without a person cannot open it. Accept, Decline, Escape and `/facts:review` are covered by tests that play Claude Code's side of the protocol, not by a real session.
  - I updated `DESIGN.md`, `ROADMAP.md`, `PLAYBOOK.md` (new section M2), `HANDOFF.md` and `README.md`, and saved one Trail learning.
  - I committed nothing.

- **Files changed:**
  - solution/.claude-plugin/plugin.json
  - solution/facts/dispatcher.py, gate.py, server.py, store.py, strategies/base.py, schema/events.schema.json
  - solution/facts/pending.py, settings.py (new)
  - solution/skills/review/SKILL.md (new)
  - tests/test_gate.py, test_hooks.py, test_launcher.py
  - tests/test_capture.py, test_pending.py (new)
  - README.md, docs/DESIGN.md, docs/ROADMAP.md, docs/PLAYBOOK.md, docs/HANDOFF.md
  - .trail/learnings/2026-12-07-plugin-settings-reach-only-the-hooks-bruce.md (new)

- **Where it stands:** waiting for them. M2 is built and tested, not committed. The demo needs a person: playbook steps 2.1 to 2.7, of which 2.3 is the first time anyone presses Escape on the form.
