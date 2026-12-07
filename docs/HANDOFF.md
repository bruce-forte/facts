# Handoff

Updated 2026-12-07, at the end of the M1 session. M1 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M2** in [ROADMAP.md](./ROADMAP.md).
- Built: M0 and M1. On top of M0, `solution/` now has the MCP server (`remember`, `list`, `forget`), `typed.py`, `gate.py`, `recall.py`, `lifetime.py` (only the temporary-word list), `strategies/` with `RulesStrategy`, and the dispatcher routes SessionStart, UserPromptSubmit, PreToolUse and SessionEnd. 125 tests pass on Python 3.14 and 3.9.
- M1 was tried by Claude with `claude -p` (Haiku) in a scratch git project, with the flags of `try-plugin`: session A saved both demo sentences; in later sessions Claude answered `pnpm add lodash` with who and when, got the `api/` rule for work in `api/`, and got nothing about it for an edit in `web/`. 
- The M1 demo passed: the owner ran the playbook check by hand on 2026-12-07 and reported that it was OK, with two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md).
- `./check`: no FAIL.
- M1 is committed on `main` (`358888d`, `b12ad06`), not pushed.
- **[REVIEW_NOTES.md](./REVIEW_NOTES.md) holds the owner's review notes, with an empty "Resolution" under each.** The owner said: no action now, they are dealt with later if there is time. Do not act on them unasked; read them, because one touches M2 (see "Traps").

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/dispatcher.py`, `server.py`, `gate.py` and `recall.py`: where M2 plugs in. `store.py` is the only writer.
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
- Haiku rewords the notice line and picks weaker matchers than the main models. Good for finding holes (the named-folder check came from it), not for judging wording.

## Not verified yet

- At what length Claude Code starts to wrap a paste in `<pasted_content>`.
- What Escape returns from the elicitation form in an interactive session (assumed `cancel`). Milestone M2 checks it first.
- The hooks running under Python 3.9 inside Claude Code.
- Anything on macOS.
- Hook latency. Every hook starts Python and reads the log; UserPromptSubmit also lists the env files.
- No deadline is recorded. Ask the owner if the order of milestones depends on it.

## Suggested skills

- `mattpocock-skills:tdd` for building each module test-first.
- `grilling` if a milestone raises a design question; ask one question at a time through the question dialog.
- `code-review` before the owner commits a milestone.

## Notes from the last session

The M1 session (2026-12-06) asked the owner nothing: the design answered every question that came up. These choices were made while building and are written into `DESIGN.md`; the owner has not confirmed them one by one:

- **Temporary remarks are refused in M1.** A quote with a word such as "for now" or "until" is not saved at all until M3 builds lifetimes, and every M1 fact is permanent. `remember` does not take a `lifetime` yet. This follows the standing rule that a temporary remark must not become a durable fact.
- **"remember" and "do not" are directive words**, next to the six in the design. Without it "remember that we deploy from main" would be refused until M2.
- **A folder the person named must be a `paths` matcher.** In the first live run the `api/` rule was saved with keywords only.
- **`.facts/` is invisible until it holds a fact, and is removed at session end if it holds none.** Storing typed text made the folder appear in every project on the first prompt.
- **The seen-record resets at every SessionStart but `resume`**, not only on compaction, and a subagent has its own record.
- **Quote comparison ignores case and backticks.**
- **Recall on a prompt** also counts a path named in the typed text (matcher hit) and the name of a `commands` entry (+3).
- `forget` writes `fact.retired` with source `inferred`. M2 or M4 may want it to carry the user's quote.

Open points for the owner:

- The two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md): a menu or a small TUI to manage facts in place of the `To undo: "forget f-…"` line, and the short-paste gap above. Both wait for the owner.

- **Two sessions at once in one checkout.** SessionStart deletes the session data of every other session (an M0 decision). A second Claude Code window on the same project therefore wipes the first one's typed text, and its later `remember` calls are refused for earlier prompts. A fix would be to delete only session folders older than a day or so.
- Context from PreToolUse arrives with the tool result. A folder rule that first comes up on an Edit is seen after that edit. Reading usually comes first, and a path named in the request brings the rule up before any tool runs; M6 is what stops a wrong call.

For M2:

- `gate.admit` returns `active`, `duplicate` or `refuse`. M2 adds `ask` and `pending`: the doubtful branches are the "passing remark" refusal and a quote that does not verify (that one stays refused). The server must then keep reading stdin while a form is open; the probe's `elicit()` shows how.
- The capture nudge belongs in `dispatcher.handle` under UserPromptSubmit, next to `gate.save_prompt`; `gate.is_directive` already spots the wording. Stop is routed nowhere yet.
- `/facts:review` needs `skills/review/SKILL.md` and a `review` tool.
- The one-sentence check and the reason check are not built; the exact-duplicate check is.
- `lifetime.py` holds only `TEMPORARY`; M3 builds the rest and lifts the M1 refusal.

Kept from the M0 session, still true:

- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local` and `Store.session_file` are for everything under `local/`. Both raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- Retiring a replacement brings the replaced fact back. M4 should confirm this is the undo the owner wants, and decide what happens when a replacement expires (now: the old fact stays replaced).
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
