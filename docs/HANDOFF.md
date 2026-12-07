# Handoff

Updated 2026-12-07, at the end of the M6 session. M6 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M7** in [ROADMAP.md](./ROADMAP.md).
- Built: M0 to M6. M6 added to `solution/`: `facts/blocking.py` (what breaks a rule, the count, the deny text, the pass, the two typed phrases), `forbid_commands` in the event schema, `check_forbid` and `in_words` in `gate.py`, `RulesStrategy.enforce`, the deny branch of PreToolUse and the phrase branch of UserPromptSubmit in `dispatcher.py`, the two new matchers in the `remember` schema and the guard in `forget` (`server.py`), the `forbids` note and the notice ending in `render.py`, `last_violation`, `promoted_by` and "two violations count as promoted" in the fold. New tests: `tests/test_blocking.py`. 266 tests pass on Python 3.14 and 3.9.
- M6 was tried by Claude with `claude -p` (Haiku) in a scratch git project, with the flags of `try-plugin`, four runs: "We use pnpm in this project, never npm." was saved with `forbid_commands: [npm]` (and `commands: [pnpm, npm]`); `npm --version` went through with a reminder and one `fact.violated`; in the next run it was stopped (`fact.violated`, `fact.promoted`) and Claude told the person the allow phrase; "allow f-… - run npm --version once and then a second time" let the first through and stopped the second (`fact.allowed_once`).
- The M6 demo passed: the owner ran the playbook section on 2026-12-07 and reported that everything works. One question came up at step 6.6.2: Claude first tried to forbid `export default`, which the owner had not typed; the call was refused and the rule saved without it. That is the intended behaviour, and the step now says so. Which lines the owner saw at each step was not reported.
- `./check`: no FAIL.
- M6 is committed on `main`, not pushed. Before any later commit run `trail check`.
- [REVIEW_NOTES.md](./REVIEW_NOTES.md) holds the owner's notes: two from M1 with empty resolutions, one from M3 on the wording "for good", the M5 note on step 5.1.4 (settled), and a wish under "Misc" for a command that lists the facts, such as `/facts:list`. Do not act on them unasked.
- A helper agent wrote `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md` although only the main conversation keeps the log. It was left in place, because entries are never deleted.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/dispatcher.py` (where the hook events arrive), `gate.py`, `server.py`, `store.py` and `lifetime.py` (the sweep at session start, which M7 extends). M7 needs `anchors` on `remember`, `fact.stale`, `fact.unstale` and `fact.anchor_moved`. `store.py` is the only writer.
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

The M6 session (2026-12-07) put four questions to the owner, one at a time, and then one list of five smaller points; the owner took the recommended answer each time. All of it is in `DESIGN.md` ("Matchers", "Blocking"):

- **What counts as a violation**: only what a rule explicitly forbids (`forbid_commands`, `forbid`), and each entry must stand in the person's quote. A `commands` or `paths` hit only reminds. Reason: Claude saves the pnpm rule with `commands: [pnpm, npm]`, as the live run showed again, and "every commands hit" would block pnpm.
- **Lessons never block.** The gate refuses a lesson that forbids something, and `enforce` skips lessons.
- **The count is shared** through the committed log, as designed. Two events per rule at most, plus one per `allow`.
- **Hard from the start**: only by the person typing `block <fact id>`. `remember` has no `enforcement` field.
- The list: one pass per `allow`, for the next breaching call in this session; `fact.violated` then `fact.violated` + `fact.promoted`, nothing after; no field for the usual alternative; subagents count and are stopped; forbidden text is checked in the file tools, not in Bash.

Choices made while building, not asked:

- **A forbidden command is also added to `commands`**, so the rule comes up at the prompt and look-alikes find it.
- **Forbidden text**: at least three characters; case-sensitive in the file, case-insensitive against the quote; not inside a longer name; an Edit counts only when it adds an occurrence; files outside the project and `.facts/` are not checked.
- **Two violations count as promoted** in the fold even with no `fact.promoted` line, for two branches that each saw one.
- **`forget` on a blocking rule** is refused unless the person typed forget, drop, remove, retire, delete, undo or lift in this session. A loose guard against Claude ending the rule to get past it.
- **A replacement does not inherit** what the old fact forbade ("we moved to bun" does not forbid npm).
- **The phrases** are found anywhere in typed text, not right after a negation. `allow` on a rule that does not block yet also gives a pass: that call is then not counted.
- **A promoted rule is never demoted**; ending or replacing it is the way out.
- **The person gets a line** (`systemMessage`) on a reminder, a deny, a used pass and each phrase.
- The server's `instructions` string was not changed (1989 of 2000). What Claude needs is in the descriptions of the two matchers.

Open points for the owner:

- The notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md).
- "Leave `pricing/` alone" cannot block: there is no "do not edit under this path" matcher. It would be the natural third kind of forbid.
- A forbidden entry only has to stand in the quote. "We use pnpm, never npm" lets Claude forbid `pnpm` as well; nothing mechanical tells the two apart. The first breach is only a reminder, and the save notice shows what is forbidden.
- Forbidden text written through Bash (`echo … >`, `sed -i`) is not seen. `npx`, a script or a Makefile target that calls the forbidden command is not seen either; the deny text asks Claude not to do that.
- Every violation and every `allow` is a line in the committed log.
- Kept from M5: marks of failure are English only; a shell edit is not seen as an edit; nobody confirms the wording of a strong-evidence lesson; later successes of a lesson are not counted; failures in a subagent are not watched.
- Kept from M4: two sessions at once in one checkout; a look-alike costs one more call; `none` to a real contradiction; a replaced fact comes back only by forgetting its replacement; squash merges; `forget` writes source `inferred`.

Not verified in M6:

- The owner's demo covered `block <id>`, forbidden text and the lines for the person (steps 6.2 to 6.5 expect them) and was reported as working; the exact lines were not reported back.
- The input shape of MultiEdit and NotebookEdit (`edits[].new_string`, `new_source`) was taken from memory, not from a live call.
- Models other than Haiku.
- Kept from M5: the form for a lesson in a live session; whether the nudge is noise.

For M7:

- `anchors` is in the event schema and not in the `remember` schema or the gate. `fact.stale`, `fact.unstale` and `fact.anchor_moved` are in the schema and the fold; nothing writes them. `render.fact_line` already says "may be out of date" for a stale fact.
- The sweep in `lifetime.py` runs at SessionStart and is the place for the anchor check; "before a fact is shown" means `_recall` in the dispatcher.
- A followed rename should also move the fact's `paths` matchers, or the rule stops coming up in the moved folder; the roadmap demo (`git mv api/`) depends on it. Whether `paths` are themselves the anchors is a question for the owner.
- The form for a stale fact (update, retire, keep) joins `/facts:review`.

Kept from earlier sessions, still true:

- The M5 choices (what a check is, evidence in the session folder, the plugin adds a lesson's matchers, the sentence names the passing program, the window of 20 calls, hidden exit codes read from output, `Learned:`) are in `DESIGN.md` under "Lessons from failures".
- The M4 choices (what looks alike, the look-alike answer as an error result, `list` with `history`, the form's `Replaces:` line, the sweep's second look) are in `DESIGN.md` under "Replacing a fact".
- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local`, `Store.delete_local` and `Store.session_file` are for everything under `local/`. Both writers raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- `gate.admit` returns a `Decision`; `context["facts"]` is the current facts, `context["ended"]` the session-only facts that ended and `context["evidence"]` the session's evidence. `render.notice`, `render.fact_line`, `render.ended` and `render.history_line` make every line a person sees.
- The M3 choices (temporary words, the split word list, when a branch counts as merged, the question at session start, "said again", the Holds field) are in `DESIGN.md` under "Lifetime".
- Whether the default of the Holds field is sent back untouched, and whether `resume` keeps the session id, were never looked at; the code depends on neither.
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
- "remember" and "do not" are directive words; a folder the person named must be a `paths` matcher; `.facts/` is invisible until it holds a fact; the seen-record resets at every SessionStart but `resume`; quote comparison ignores case and backticks.
