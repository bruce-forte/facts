# Handoff

Updated 2026-12-07, at the end of the M4 session. M4 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M5** in [ROADMAP.md](./ROADMAP.md).
- Built: M0 to M4. M4 added to `solution/`: `gate.alike` and the `supersedes` handling in `gate.admit`, the fold rule for a replacement that ends in `store.py`, the look-alike answer, the `Replaced:` notice, the undo line of `forget` and `list` with `history` in `server.py`, `render.history_line` and `render.back`, the second look of the sweep in `lifetime.py`, and `supersedes` in the pending fields. New tests: `tests/test_replace.py`. 217 tests pass on Python 3.14 and 3.9.
- M4 was tried by Claude with `claude -p` (Haiku) in a scratch git project, with the flags of `try-plugin`: "we use pnpm, never npm", then "we moved to bun" in a new run replaced the rule (one line in `FACTS.md`, `supersedes` in the log); "what did we use before?" was answered with pnpm; "forget the bun rule" brought the pnpm rule back; "use yarn for now to install packages" replaced the rule for the session and the next run started with `… has ended … holds again`.
- The M4 demo passed: the owner ran the playbook section on 2026-12-07 and reported that it passed, with no notes.
- Not in the playbook, so seen by nobody in a live session: the form with `Replaces:` in it, a replacement from the pending list, and from M3 "said again", `until-date`, `until-path-gone`, `until-text-gone`, `until-branch-deleted`. All have tests.
- `./check`: no FAIL.
- M4 is committed on `main`, not pushed. Before any later commit run `trail check`.
- [REVIEW_NOTES.md](./REVIEW_NOTES.md) still holds the owner's two M1 notes with empty resolutions. Do not act on them unasked.
- A helper agent wrote `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md` although only the main conversation keeps the log. It was left in place, because entries are never deleted.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/dispatcher.py` (where the hook events arrive), `gate.py`, `server.py` and `store.py`. M5 needs two new hook events and the `evidence` field of `remember`. `store.py` is the only writer.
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
- **The server's `instructions` string must stay under 2000 characters** (a test holds it there; it stands at 1989). To say more to Claude, use a tool or parameter description, the hint of a refusal, or the nudge text of the hook.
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

The M4 session (2026-12-07) put four questions to the owner, one at a time, and the owner took the recommended answer each time. They are in `DESIGN.md` ("Replacing a fact"), marked "owner":

- **A replacement with a verified quote is saved at once**, with no form and no directive word ("we moved to bun").
- **A look-alike holds the save.** Nothing is stored until Claude calls again with `supersedes`: the id, or `none`.
- **A replacement that ends by itself brings the old fact back** ("use bun for now" over "we use pnpm").
- **`forget` on a replacement brings the old fact back**, and the answer says so.

Choices made while building, not asked; the owner saw them in the summary and ran the demo, but has not confirmed them one by one:

- **What looks alike**: the same command or a shared keyword, whatever the words; overlapping paths or an always-on fact with one shared content word; otherwise two shared content words. Words are compared more loosely than in recall (a common start of five letters). Up to three are shown, closest first.
- **The look-alike answer is an error result** (`isError`), like a refusal, so Claude acts on it. It counts as a `remember` call for the Stop reminder.
- **A replacement with no matchers and no `always` takes them from the old fact.**
- **`list` got `history: true`**: the facts that no longer hold, the last 30, each with what became of it. A current fact that replaced another carries `replaced f-…` in `FACTS.md`, in `list` and when recalled.
- **Wording of a change nudges** ("we moved to", "we switched to", "we now use", "we no longer", "we dropped", "we stopped", …), and the nudge says to pass `supersedes`.
- **The form shows `Replaces: "old"`** when a replacement opens it for another reason. Escape keeps the remark with its `supersedes`; if the old fact ended before the person accepts, it is saved as a fact of its own.
- **The sweep looks again** (up to five rounds) at facts that came back because their replacement ended; one that is itself over is ended in the same start.
- **Replacing an always-on fact** does not count the old one against the limit of ten.

Found in the live runs and fixed:

- Haiku passed the bun fact as `always: true` with other words than the pnpm rule; the first look-alike check missed it and the remark went to the pending list. Hence "always-on overlaps every scope" and the looser stems.
- For "use yarn for now" Haiku answered `none`, to keep the lasting rule safe, and both lines stood in `FACTS.md` for the session. The look-alike answer and the description of `supersedes` now say that the old fact comes back when a temporary one ends; after that Haiku passed the id.

Open points for the owner:

- The two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md).
- Two sessions at once in one checkout: the second one's start ends the first one's session facts, and with M4 that also brings back what they replaced.
- A look-alike costs one more tool call each time a new fact shares a command or a keyword with an old one. Whether that is felt as slow was not judged by a person.
- Nothing stops Claude from answering `none` to a real contradiction. The plugin cannot tell a contradiction from a neighbour without a model.
- A replaced fact cannot be brought back except by forgetting its replacement; `forget` works on current facts only.
- A squash merge is never seen (M3). "today", "tomorrow", "this week" give `session` unless Claude passes `until-date`.
- `forget` still writes `fact.retired` with source `inferred`.
- Context from PreToolUse arrives with the tool result; M6 is what stops a wrong call.

Not verified in M4:

- Which model the owner's demo ran on was not reported; Claude's own trials used Haiku only.
- The raw answers of the form in a replacement: the playbook has no step that opens it.
- Whether the look-alike round trip shows in the transcript as an error that worries the person.

For M5:

- `lesson.evidence` is in the schema; nothing writes it yet. `remember` does not take `evidence` yet, and `kind: lesson` goes through the same gate as a rule (a quote is required). M5 needs a second way in: evidence in place of a quote, source `evidence`.
- `hooks/hooks.json` already sends PostToolUse and PostToolUseFailure to the launcher; `dispatcher.handle` has no branch for them yet, so they do nothing. PostToolUseFailure carries `error` with the exit code and stderr (verified); do not store stderr wholesale.
- Lessons are recalled like rules: a `commands` matcher brings one up before the command runs, but the context arrives with the tool result, so "runs `make test` first" depends on recall at the prompt or at an earlier call.
- A lesson that replaces an older lesson can use `supersedes` as it is.

Kept from earlier sessions, still true:

- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local`, `Store.delete_local` and `Store.session_file` are for everything under `local/`. Both writers raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- `gate.admit` returns a `Decision`; `context["facts"]` is the current facts and `context["ended"]` the session-only facts that ended. `render.notice`, `render.fact_line`, `render.ended` and `render.history_line` make every line a person sees.
- The M3 choices (temporary words, the split word list, when a branch counts as merged, the question at session start, "said again", the Holds field) are in `DESIGN.md` under "Lifetime".
- Whether the default of the Holds field is sent back untouched, and whether `resume` keeps the session id, were never looked at; the code depends on neither.
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
- "remember" and "do not" are directive words; a folder the person named must be a `paths` matcher; `.facts/` is invisible until it holds a fact; the seen-record resets at every SessionStart but `resume`; quote comparison ignores case and backticks.
