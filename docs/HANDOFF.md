# Handoff

Updated 2026-12-07, at the end of the M2 session. M2 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M3** in [ROADMAP.md](./ROADMAP.md).
- Built: M0, M1 and M2. M2 added to `solution/`: `pending.py` (pending and declined lists, form count), `settings.py`, `skills/review/SKILL.md`, the `review` tool and the form in `server.py`, the tiers `ask`, `pending` and `amend` in `gate.py`, the nudge and the Stop reminder in `dispatcher.py`, and the `userConfig` option `why` in `plugin.json`. 158 tests pass on Python 3.14 and 3.9.
- M2 was tried by Claude with `claude -p` (Haiku) in a scratch git project, with the flags of `try-plugin`: a rule said in passing was saved; a vague remark went to the pending list (a form cannot open in such a run and comes back as cancel); a rule that was never typed was refused; with `CLAUDE_PLUGIN_OPTION_WHY=ask` in the environment Claude asked why; two rules in one message were saved as two facts, one with its "because".
- The M2 demo passed: the owner ran the playbook section by hand on 2026-12-07 and reported that it worked perfectly, with no review notes. That run was the first time a person saw the form, Escape included.
- `./check`: no FAIL.
- M2 is committed on `main`, not pushed. Before any later commit run `trail check`.
- [REVIEW_NOTES.md](./REVIEW_NOTES.md) still holds the owner's two M1 notes with empty resolutions. Do not act on them unasked.
- A helper agent wrote `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md` although only the main conversation keeps the log. It was left in place, because entries are never deleted.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/gate.py`, `server.py`, `store.py` (the fold) and `lifetime.py`: where M3 plugs in. `store.py` is the only writer.
5. [`prototypes/probe/`](../prototypes/probe/): working hook wiring, hook outputs and a standard-library MCP server with an elicitation form. Copy the mechanics, not the logging.

Read the research files in `docs/research/` only when you need the reason behind a decision or a platform detail. `ideas-vs-requirements.md` is the index; `prototype-results.md` lists what was verified and what was not.

## How to work here

- Build in `solution/`. Tests go in `tests/`, outside it. `make` lists the development tasks.
- Try the plugin with `./try-plugin <another project>`, never in this repo. Restart it after every change to the plugin.
- A milestone is done when its tests pass on the system Python and on 3.9, its demo behaves as written, and `./check` shows no new FAIL. The demo needs a person: ask the owner to run it and report.
- The work log in `.worklog/` is part of the hand-in. `CLAUDE.md` says how; one new file after every reply.
- Git history must stay as it is: no squash, rebase or force-push. Commit when the owner asks.
- If you change a decision, change `DESIGN.md` in the same commit and say why in this file.
- [PLAYBOOK.md](./PLAYBOOK.md) is the demo script a person runs. After every milestone add its section there, with the exact words to type and what to expect, and re-check the earlier sections.

## Traps met so far

- Two guard hooks on this machine read the text of shell commands and block on certain words. A command that mentions a credentials file, or the phrase for turning Trail skills on, is refused even inside a heredoc. Write such text with the file tool instead of the shell.
- `./check` scans every pushable file for key-shaped strings, including a URL with a user name and password in it. Keep examples and test fixtures free of them.
- Never log the hook environment: it contains a session credential. The probe did this once.
- `fastjsonschema` must be 2.21.2; newer versions fail on Python 3.9. Vendor with `uv pip install --target`.
- This machine runs Python 3.14. Use `uv run --python 3.9` to test the 3.9 target.
- `python -m py_compile` leaves `__pycache__` behind; it is gitignored.
- The same guard also refuses a shell command that names an env file, so tests build that file name from two strings (`helper.ENV_FILE`) and such test files are written with the file tool.
- Tests that need a key-shaped string build it at run time from pieces (`tests/helper.py`), so `./check` finds nothing.
- `solution/facts/secrets.py` has the name of a standard-library module. It is safe only while `solution/facts/` itself is never on `sys.path`; the launcher's `-I` flag and the package imports see to that. Never run a file in that folder with plain `python3 file.py`.
- Start hooks with `sh run.sh`, not `run.sh`: an install can lose the executable bit.
- A `claude -p` run started from inside a Claude Code session has `CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS` in its environment. Its value is a session id, which every event carries, so the secret check refused every fact until names ending in `SESSION_ID(S)` were exempted. If a live run refuses everything with "a value from this project's env files or environment", look for a variable of this sort first.
- The MCP server lives through `/clear`, and is never told the session id. It learns it from the note the PreToolUse hook leaves for each call (`gate.note_call`, `gate.find_call`). Any new tool gets this for free as long as its name starts with `mcp__plugin_facts_`.
- **A short paste looks typed.** The owner found (REVIEW_NOTES.md, "Paste Discrepancy") that Claude Code wraps a paste in `<pasted_content>` only above some length, the point where the prompt box shows "Pasted X lines". Below it the pasted words arrive as plain prompt text, and `typed.py` cannot tell them from typed ones, so a quote from a short paste verifies. The threshold was not measured. Playbook step 1.4.2 pastes one short sentence and so does not show what it claims; it needs a longer paste. Not fixed, on the owner's word.
- A trial with `claude -p` needs `< /dev/null`, or it waits three seconds for stdin and prints a warning.
- **Plugin settings reach hooks only.** Claude Code sets `CLAUDE_PLUGIN_OPTION_<KEY>` for hook processes, not for the MCP server (documented; `${user_config.KEY}` in `.mcp.json` was not tried, because nobody knows what it becomes under `--plugin-dir`). The PreToolUse hook therefore writes the settings into the call note, and the server reads them with `gate.call_settings`. Under `--plugin-dir` no settings dialog appears; a variable set in the shell that starts Claude Code does reach the hooks (seen in a live run), which is how the playbook tries the setting.
- A run with `claude -p` cannot show a form: the answer is `cancel`, so every doubtful remark lands in the pending list. Good for testing that path, useless for the form.
- A session folder under `local/session/` is gone after each `claude -p` run, so a follow-up run with `-c` cannot verify a quote from the run before.
- Do not cut text out of a file with `s.index('    if event == "SessionStart":')`: the same line stands in `_plain_warning` at the top of `dispatcher.py`. It cost one restore.
- Haiku rewords the notice line and picks weaker matchers than the main models. Good for finding holes (the named-folder check came from it), not for judging wording.

## Not verified yet

- What exactly Escape returns from the form, and whether an empty optional field comes back as `""` or is left out. The owner's demo showed the behaviour is right (Escape keeps the remark for later); the raw answers were not looked at, and the code handles both.
- Whether the Stop reminder is felt as noise. It fires once per turn, only after strong wording and no `remember` call; Claude is told to end the turn silently if it was a one-off, and may still write a line.
- Whether the settings dialog appears at a marketplace install and what the variable holds when the person never chose (the code falls back to `save` for anything unknown).
- At what length Claude Code starts to wrap a paste in `<pasted_content>`.
- The hooks running under Python 3.9 inside Claude Code.
- Anything on macOS.
- Hook latency. Every hook starts Python and reads the log; UserPromptSubmit also lists the env files.
- No deadline is recorded. Ask the owner if the order of milestones depends on it.

## Suggested skills

- `mattpocock-skills:tdd` for building each module test-first.
- `grilling` if a milestone raises a design question; ask one question at a time through the question dialog.
- `code-review` before the owner commits a milestone.

## Notes from the last session

The M2 session (2026-12-07) asked the owner one question: what should happen when a clear rule comes with no reason. The answer: by default save it without asking, and make the other two behaviours (Claude asks once; the form always opens) a setting chosen when the plugin is installed. That is the `why` option.

Choices made while building, written into `DESIGN.md`; the owner has not confirmed them one by one:

- **Accept writes two events**, `fact.added` with tier `pending` and then `fact.confirmed`, so the log shows that a person said yes. A fact saved without a form is one `fact.added` with tier `active`, as before.
- **`fact.confirmed` may carry `reason`** (schema changed). It is how a reason said later is added to a fact that had none; the fold applies it. It works in every `why` mode.
- **The form has no lifetime field yet.** A "this session" choice without the M3 sweep would make facts that never end. M3 adds the field.
- **The form has an optional Why field**, filled with the reason if Claude passed one.
- **Only one kind of doubt opens the form**: the quote verifies but has no directive word. A quote that does not verify stays refused.
- **A subagent's `remember` goes to the pending list** when its quote verifies, with no form. In M1 it was refused.
- **A reason in the quote must be passed**: "because", "so that", "in order to" or "otherwise" in the quote and an empty `reason` is a refusal with a hint.
- **One sentence** is checked by looking for text after the first full stop, with a short list of abbreviations let through.
- **Declined remarks are kept as hashes** of the text and of the quote. They block only a doubtful proposal; the same thing said as a clear rule is saved.
- **Softer wording nudges too** ("we should", "I prefer", "would be nicer"): the first live run showed that without it Haiku does not call `remember` for a vague remark, and then no form opens. The Stop reminder is kept to strong wording.
- **Forms of the `why: form` setting do not count** towards the three per session.
- **Any save settles the pending remark with the same text.**
- **Session start tells the person how many remarks wait** (a `systemMessage`, on startup and clear only).
- **Review drops** a waiting remark whose path is gone or whose text is known by now, and says so.

Open points for the owner:

- The two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md). The first (a menu to manage facts) is closer now: `/facts:review` shows that a tool can walk a list with forms, and the same could serve "forget".
- Two sessions at once in one checkout still wipe each other's typed text (M0 decision, see the M1 notes in git history).
- Context from PreToolUse arrives with the tool result; M6 is what stops a wrong call.
- `forget` still writes `fact.retired` with source `inferred`.

For M3:

- `gate.admit` refuses a quote with a temporary word; M3 turns that into a lifetime. `remember` needs the `lifetime` argument, the form needs its lifetime field (`_ask` and `_settle` in `server.py`), and `gate.nudge_word` should then nudge on temporary wording too (now it stays silent).
- `fact.confirmed` already carries `lifetime` in the schema and the fold.
- A session-only fact needs the sweep at SessionStart; `dispatcher.handle` is where it goes, before recall.
- Pending remarks carry `lifetime` in their stored fields (`pending.FIELDS`).

Kept from earlier sessions, still true:

- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local`, `Store.delete_local` and `Store.session_file` are for everything under `local/`. Both writers raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- Retiring a replacement brings the replaced fact back. M4 should confirm this is the undo the owner wants, and decide what happens when a replacement expires (now: the old fact stays replaced).
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
- Temporary remarks are refused until M3; "remember" and "do not" are directive words; a folder the person named must be a `paths` matcher; `.facts/` is invisible until it holds a fact; the seen-record resets at every SessionStart but `resume`; quote comparison ignores case and backticks.
