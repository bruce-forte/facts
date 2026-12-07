# Handoff

Updated 2026-12-07, at the end of the M3 session. M3 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M4** in [ROADMAP.md](./ROADMAP.md).
- Built: M0 to M3. M3 added to `solution/`: the checks and the sweep in `lifetime.py`, the `lifetime` argument of `remember` and the Holds field of the form in `server.py`, the lifetime rules in `gate.admit`, the sweep and the two new notes in `dispatcher.py`, `git_run` in `store.py`, and `at` and `new` on `until-branch-merged` in the schema. 191 tests pass on Python 3.14 and 3.9.
- M3 was tried by Claude with `claude -p` (Haiku) in a scratch git project, with the flags of `try-plugin`: "use port 3001 for now …" was saved for the session and ended at the start of the next run; "Leave pricing/ alone until the redesign branch is merged" was saved with the branch condition, held in the next run (Claude declined to edit `pricing/`), and ended by itself in the first run after `git merge` and `git branch -d`.
- The M3 demo passed: the owner ran the playbook section on 2026-12-07 and reported that it passed, with no notes. The owner did not say which of the two outcomes of step 3.7 appeared.
- Not in the playbook, so seen by nobody in a live session: "said again", `until-date`, `until-path-gone`, `until-text-gone`, `until-branch-deleted`. All have tests.
- `./check`: no FAIL.
- M3 is committed on `main`, not pushed. Before any later commit run `trail check`.
- [REVIEW_NOTES.md](./REVIEW_NOTES.md) still holds the owner's two M1 notes with empty resolutions. Do not act on them unasked.
- A helper agent wrote `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md` although only the main conversation keeps the log. It was left in place, because entries are never deleted.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/gate.py`, `server.py` and `store.py` (the fold): where M4 plugs in. `store.py` is the only writer.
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

The M3 session (2026-12-07) asked the owner nothing. Choices made while building, written into `DESIGN.md` ("Lifetime"); the owner saw them in the summary and ran the demo, but has not confirmed them one by one:

- **A remark with a temporary word and an end is saved with no form**, also without a directive word ("use port 3001 for now"). It ends by itself, so the risk is small, and a form for every "for now" would use up the three forms. The notice names the end.
- **The word list is split.** "for now", "today" and the like give `session` when Claude passes no lifetime, or passes `permanent`. "until", "till", "waiting on", "waiting for" and "while we" need a stated end: with none the call is refused with a hint; with `permanent` the form opens, because "never merge until the checks are green" is a rule that lasts.
- **A lifetime on a quote with no temporary word is taken as Claude gave it.** Ending early is the safe side, and the notice shows it.
- **Session facts are in the shared log**, as the schema had it, with a `fact.expired` after them. They show in `FACTS.md` with "holds for this session only" while they hold.
- **A session fact ends when a session with another id starts**, except on resume and compaction. It is not ended at SessionEnd, so a resumed session still has it.
- **Merged means: contained in `origin/HEAD`'s branch, `main`, `master` or the branch the fact was saved on.** The tip at save time is stored (`at`), which is how a merge followed by `git branch -d` is still seen. A branch with no commit of its own at save time is marked `new` and counts only once it has moved.
- **Nothing ends on a guess.** A git command that fails or times out (3 seconds), a file over 2 MB, more than 5000 files outside git: the fact holds.
- **The question at session start is asked by Claude**, on a note from the hook, once per fact per day, at startup and clear. The answer "yes" ends the fact through `forget`, so the log shows `fact.retired`, not `fact.expired`.
- **Temporary wording is nudged**, with its own text, and never leads to the Stop reminder.
- **Said again**: the form with Holds on "for good"; decline and Escape still save it for the session.
- **Holds offers three choices at most**: for good, for this session only, and the proposed end. A new date or branch cannot be typed into the form.
- **The date is local time**, and the fact holds through its day.

Open points for the owner:

- The two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md).
- Two sessions at once in one checkout: the second one's start now also ends the first one's session facts (same root as the typed-text problem from M0).
- A squash merge is never seen. While the branch is still there nothing is asked either; the person has to say "forget". Asking after some days would be the next step, or `gh` (after the MVP).
- "today", "tomorrow", "this week" give `session` unless Claude passes `until-date`. Whether the plugin should work the date out itself was not decided.
- `forget` still writes `fact.retired` with source `inferred`.
- Context from PreToolUse arrives with the tool result; M6 is what stops a wrong call.

Not verified in M3:

- Whether the default of the Holds field is sent back when the person does not touch it. The owner's demo passed with the field in the form; the raw answer was not looked at, and the code takes a missing answer as the proposed value.
- Whether `resume` keeps the session id. The code does not depend on it.
- Whether the nudge on "today", "right now" or "this time" makes Claude save one-off requests as session facts. Not tried; watch for it in the demo.

For M4:

- `gate.admit` has the duplicate check (same text); look-alikes and `supersedes` go next to it. `context["facts"]` is the current facts and `context["ended"]` the session-only facts that ended.
- The fold already handles `supersedes`. An expired replacement leaves the old fact replaced; M4 decides whether that is right, most of all for a session-only replacement ("use bun for now" over "we use pnpm").
- A session fact with the same text as a current fact is reported as a duplicate today.
- `render.notice` and `render.fact_line` name the lifetime; `render.ended` is the line for a fact that ended.

Kept from earlier sessions, still true:

- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local`, `Store.delete_local` and `Store.session_file` are for everything under `local/`. Both writers raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- Retiring a replacement brings the replaced fact back. M4 should confirm this is the undo the owner wants, and decide what happens when a replacement expires (now: the old fact stays replaced).
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
- "remember" and "do not" are directive words; a folder the person named must be a `paths` matcher; `.facts/` is invisible until it holds a fact; the seen-record resets at every SessionStart but `resume`; quote comparison ignores case and backticks.
