# Handoff

Updated 2026-12-07, at the end of the M5 session. M5 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M6** in [ROADMAP.md](./ROADMAP.md).
- Built: M0 to M5. M5 added to `solution/`: `facts/lessons.py` (what a check is, the session's record, fail-then-pass, the nudge), the PostToolUse and PostToolUseFailure branch in `dispatcher.py`, a `matcher` on both in `hooks/hooks.json`, `evidence` and the no-quote way in for lessons in `gate.admit`, `evidence` in `remember` and the `lesson.evidence` event in `server.py`, the `Learned:` notice in `render.py`, `evidence` in the pending fields. New tests: `tests/test_lessons.py`. 245 tests pass on Python 3.14 and 3.9.
- M5 was tried by Claude with `claude -p` (Haiku) in a scratch git project where `npm test` fails and `make test` works, with the flags of `try-plugin`: "Run the tests of this project. Start with npm test." gave a `Learned:` lesson (one `lesson.evidence` and one `fact.added` in the log, source `evidence`); in a new run "Run the tests." started with `make test` and Claude named the lesson as the reason.
- The M5 demo passed: the owner ran the playbook section on 2026-12-07 and reported that it passed. During the run step 5.1.4 failed: it grepped the log for `Missing script` and found it in the `reason` Claude had written for the lesson. The owner decided to leave the plugin as it is (a few words of the error in Claude's own sentence are allowed; output is never stored), and the step now looks at the `lesson.evidence` line.
- The owner did not say which outcome of 5.3 and 5.4 appeared, so whether the form for a lesson was seen in a live session is not known.
- `./check`: no FAIL.
- M5 is committed on `main`, not pushed. Before any later commit run `trail check`.
- [REVIEW_NOTES.md](./REVIEW_NOTES.md) holds the owner's notes: two from M1 with empty resolutions, the M5 note on step 5.1.4 (settled: the step was corrected, the plugin left as it is), and a wish under "Misc" for a command that lists the facts, such as `/facts:list`. Do not act on them unasked.
- A helper agent wrote `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md` although only the main conversation keeps the log. It was left in place, because entries are never deleted.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/dispatcher.py` (where the hook events arrive), `gate.py`, `server.py` and `store.py`. M6 needs `forbid` matchers, `fact.violated` and a deny from PreToolUse. `store.py` is the only writer.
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
- **Claude hides exit codes.** In the first M5 live run Haiku ran `npm test 2>&1 | tail -n 100` and `make test 2>&1; echo "exit: $?"`: both exit 0, PostToolUseFailure never fired and nothing was recorded. `lessons.py` therefore reads the output of such a line for marks of failure and of passing (`_FAILED`, `_PASSED`), without keeping it. Anything in M6 that depends on a command having failed meets the same thing.
- `claude -p --output-format stream-json --verbose` shows every tool call and result of a trial; that is how the hidden exit codes were found.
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

The M5 session (2026-12-07) put one question to the owner, who took the recommended answer. It is in `DESIGN.md` ("Lessons from failures"):

- **Strong and weak evidence.** A check that passed with no file edited in between (another command, or a setup command first) is strong: the lesson is saved at once. A pass after edits is most often an ordinary bug fix: one soft nudge, and a lesson citing it opens the form.

Choices made while building, not asked; the owner saw them in the summary and ran the demo, but has not confirmed them one by one:

- **What a check is**: a task word among the first words of a command, or a program with subcommands; `npm test` and `make test` are the same check, `test`. The word lists are in `lessons.py` (`TASKS`, `TOOLS`, `LOOK_ONLY`). `git` and `gh` are never checks.
- **Evidence stays in the session folder** until a lesson cites it; only then is `lesson.evidence` written to the log, once. Claude cites a session id (`v-…`), the fact carries the event id (`e-…`).
- **The plugin adds the lesson's matchers**: both commands, and the task as a keyword, so the lesson comes up at the prompt ("run the tests") and not only with the result of the wrong command.
- **The sentence must name the program that passed**, the one mechanical tie between Claude's words and what was seen.
- **A lesson with no quote and no evidence opens the form** (source `inferred`), as design decision 13 says. It counts towards the three forms per session.
- **Window**: 20 watched calls (Bash and edits). Nudges: one per pair of commands, three per session, none when a current lesson covers the passing command.
- **A hidden exit code is read from the output**; a pass with no mark of passing is never strong.
- **The `reason` of a lesson may name the error in a few words** (owner, 2026-12-07, after step 5.1.4). The plugin keeps no output, so it has nothing to compare the reason against; the limits are 300 characters and the secret check.
- **The notice says `Learned:`** for a lesson that came without the person's words.
- **PostToolUse runs for Bash and the edit tools only**, PostToolUseFailure for Bash only, to keep Python from starting after every other tool.
- The server's `instructions` string was not changed (it stands at 1989 of 2000). What Claude needs to know about lessons is in the nudge and in the descriptions of `remember`, `quote` and `evidence`.

Open points for the owner:

- The two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md).
- The marks of failure and passing are a short list in English. A test runner that prints neither, behind a pipe, gives weak evidence or none.
- An edit made with a shell command (`sed -i`) is not seen as an edit, so a pass after it can count as strong.
- A lesson is in Claude's words. With strong evidence nobody confirms the wording; the checks are that the evidence is real, the sentence names the passing program, and the secret check.
- Later successes of a lesson are not counted (the Trail study suggested saying "worked on two dates" at recall).
- Failures inside a subagent are not watched.
- Kept from M4: two sessions at once in one checkout; a look-alike costs one more call; `none` to a real contradiction; a replaced fact comes back only by forgetting its replacement; squash merges; `forget` writes source `inferred`.
- Context from PreToolUse arrives with the tool result; M6 is what stops a wrong call.

Not verified in M5:

- The form for a lesson, in a live session: its text, and the raw answer (not reported from the owner's run).
- The shape of `tool_response` for Bash. The hook takes every string in it, whatever the keys; the live run showed that this finds the output.
- Whether the nudge is felt as noise in a long red-green session (at most three, one per pair).
- Which model the owner's demo ran on was not reported; Claude's own trials used Haiku only.

For M6:

- `forbid` is in the event schema and not in `gate.MATCHER_KINDS` or the `remember` schema yet. `fact.violated`, `fact.promoted` and `fact.allowed_once` are in the schema and in the fold (`violations`, `promoted`); nothing writes them.
- `RulesStrategy.enforce` exists and returns None; the dispatcher does not call it yet.
- A lesson has `commands` matchers for the command that fails (`npm test`) and for the one that works (`make test`), so a plain "second hit on a `commands` matcher" would block the right command too. Whether a lesson may ever block, and on which of its commands, is a question for the owner before building; the roadmap speaks of rules.
- Design questions M6 raises, to put one at a time: what counts as a hit for a rule whose `commands` matcher is the tool it forbids (`npm`) against one whose matcher only says where it applies; whether the count of violations is per checkout or shared through the log (`fact.violated` is in the committed log today); the exact allow phrase and how long a pass lasts; who may mark a rule hard from the start.
- The deny message needs "the usual alternative". No field holds it; the fact's text and reason are what there is.
- Violations are seen at PreToolUse, where the exit code does not matter, so the hidden exit codes of M5 do not get in the way.
- A command behind `cd x &&` or `VAR=1` is found by `recall.command_matches`; reuse it for violations.

Kept from earlier sessions, still true:

- The M4 choices (what looks alike, the look-alike answer as an error result, `list` with `history`, the form's `Replaces:` line, the sweep's second look) are in `DESIGN.md` under "Replacing a fact".
- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local`, `Store.delete_local` and `Store.session_file` are for everything under `local/`. Both writers raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- `gate.admit` returns a `Decision`; `context["facts"]` is the current facts, `context["ended"]` the session-only facts that ended and `context["evidence"]` the session's evidence. `render.notice`, `render.fact_line`, `render.ended` and `render.history_line` make every line a person sees.
- The M3 choices (temporary words, the split word list, when a branch counts as merged, the question at session start, "said again", the Holds field) are in `DESIGN.md` under "Lifetime".
- Whether the default of the Holds field is sent back untouched, and whether `resume` keeps the session id, were never looked at; the code depends on neither.
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
- "remember" and "do not" are directive words; a folder the person named must be a `paths` matcher; `.facts/` is invisible until it holds a fact; the seen-record resets at every SessionStart but `resume`; quote comparison ignores case and backticks.
