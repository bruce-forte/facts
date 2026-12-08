# Handoff

Updated 2026-12-08, at the end of the M8 session. M0 to M8 are built; M8 (the hand-in README and `/facts:list`) is not committed yet. What is left needs a person: the full run of the playbook, an install from the marketplace, macOS. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: the owner's part of M8** (PLAYBOOK.md, section M8): the whole playbook on one project from an empty `.facts/` (8.1), an install from the marketplace (8.2), macOS if a machine is there (8.3). Then commit and push. After that the MVP is done; "After the MVP" in [ROADMAP.md](./ROADMAP.md) and the owner's review notes are what is left.
- M8, built 2026-12-08: the README in its hand-in form ("What it does", install with the real repository name, a table of commands, "Limits", `git` under "What it needs", the list of local git commands under "Network calls", "tested on Linux only"); `/facts:list` (`solution/skills/list/SKILL.md`, asked for by the owner, from their review notes; no plugin code changed, the skill calls the `list` tool); `tests/test_skills.py`; playbook steps 1.5.3 and 1.5.4 and section M8. 297 tests pass on Python 3.14 and 3.9; `make validate` passes.
- M8 was tried by Claude with `claude -p` (Haiku, Claude Code 2.1.339) in a scratch git project from an empty `.facts/`: two rules saved; `/facts:list`, `/facts:list api` and `/facts:list history` each made one `list` call with the right arguments and showed the lines as they came; a new session named pnpm with who, when and why; `npm` passed once with a reminder and was blocked the second time; "we moved to bun" replaced the pnpm rule and the history showed it; `git mv api server` wrote `fact.anchor_moved`. No form can open under `-p`.
- M8 is committed (the owner asked on 2026-12-08), not pushed by Claude.
- After M8, a fault found by the owner's dry run of the demo (step 1.2, no lesson): Claude ran the failing command and the working one in one shell line. Fixed in `lessons.py` (`_both_in_one_line`, `_first_check`; `DESIGN.md`, "Both in one line"): weak evidence, the form asks (owner's decision, 2026-12-08: a permanent fix, not a change of the script). Four new tests in `tests/test_lessons.py`. Committed; the owner pushes and installs again before the next dry run.
- A second fault from the owner's dry run (steps 1.5 and 2.2, no reminder and no block): their Claude edits files with `sed -i` through Bash, and forbidden text was checked in the file tools only. Fixed in `blocking.py` (`_shell_breach`, `_writes`; `DESIGN.md`, `forbid` under "Matchers"): a shell command that holds the text, names a covered file and can write breaks the rule (owner's decision, 2026-12-08). Two new tests and one changed in `tests/test_blocking.py`; tried through the real hook on a copy of the owner's facts (reminder, then deny; `grep` passes). Committed; the owner pushes and installs again before the third dry run.
- [DEMO.md](./DEMO.md), written 2026-12-08 on the owner's word: the script for a three-minute screencast on `~/projects/todomvc`, which takes the place of the full playbook run. Six questions were put to the owner (three-minute video with cuts, one form shown, the lesson step kept with a dry run by the owner, a clean picture through a project-scope install, voice-over, push and making the repository public are the owner's) and the script follows the answers. It is committed; the owner's dry run is open. Its last section says what Claude rehearsed (`claude -p`, Haiku, on a copy) and what failed there: Haiku did not record the build lesson (it took the plugin's hint for a request that did not come from the person). The marketplace install was never run, and the repository was private that day.
- Built: M0 to M7. M7 added to `solution/`: `facts/anchors.py` (making anchors, what is gone, rename following, the sweep, the check before a fact is shown), `anchors` in the `remember` schema and in `gate.admit`, the anchor sweep and the two notes (`MOVED`, `STALE`) in `dispatcher.py`, the stale form and `review` with `stale` in `server.py`, `_move` in the fold (`store.py`), `anchors` on `fact.unstale` in the event schema, `render.moved`, `render.stale` and the two notes on a fact's line. New tests: `tests/test_anchors.py`. 294 tests pass on Python 3.14 and 3.9.
- M7 was tried by Claude with `claude -p` (Haiku) in a scratch git project, with the flags of `try-plugin`, three runs: the `api/` rule and a rule on `api/legacy.ts` were saved with one anchor each; after `git mv api server/api` (not committed) the next start wrote two `fact.anchor_moved`, showed both lines, and `FACTS.md` listed the rules under `server/api/`; after the file was removed the start wrote `fact.stale`, and Claude called `review` with `stale: true` before answering (the form cannot open under `-p`, so the answer was "left as it is").
- The owner ran the M7 demo on 2026-12-07 and 2026-12-08 and reported that 7.6 (the stale form) works; there is no report on 7.1 to 7.5. Two playbook steps were wrong and were corrected during the run (7.6.2, 7.6.3); the plugin was right both times.
- `./check`: no FAIL.
- M7 is committed (the owner asked on 2026-12-08). The owner added two notes on M7 to `REVIEW_NOTES.md` (the form for moved things is a chore; staleness by a small model instead of the word search): not acted on, they wait for the owner's word.
- [REVIEW_NOTES.md](./REVIEW_NOTES.md) holds the owner's notes: two from M1 with empty resolutions, one from M3 on the wording "for good", the M5 note on step 5.1.4 (settled), and under "Misc" a wish for `/facts:list` (built in M8 on the owner's word; the note itself was left as the owner wrote it), for `allow` and `block` without typing an id, for a lighter way to update moved facts, and for a small model in the staleness and `ask` checks. Do not act on them unasked. The last one meets two standing decisions (no network call, no second judge model): put that to the owner before building it.
- A helper agent wrote `.worklog/2026-12-07T082809Z-userconfig-docs-facts.md` although only the main conversation keeps the log. It was left in place, because entries are never deleted.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/dispatcher.py` (where the hook events arrive), `gate.py`, `server.py`, `store.py`, `lifetime.py` and `anchors.py`. `store.py` is the only writer. M8 wrote no plugin code: the README, a skill file and a test.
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
- The same guard refuses a shell command that holds the git command for removing untracked files, also inside a heredoc that only writes it into a document. Write such a line with the file tool.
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

The M7 session (2026-12-07) put three questions to the owner, one at a time; the owner took the recommended answer each time. All of it is in `DESIGN.md` ("Staleness"):

- **Plain `paths` entries are anchors**, made by the plugin; Claude may add more, with a symbol. So the rules of M1 follow a move as they are saved.
- **Claude opens the form**: at a fresh start it is told to call `review` with `stale: true`, once per day and fact; the person sees a line at every fresh start.
- **The form's answers**: update (new words, new place), retire, keep (the dead anchor is dropped for good). Decline and Escape leave the flag.

Choices made while building, not asked:

- **Rename following compares the anchor's commit with the working tree**, not with HEAD, so `git mv` counts before the commit. The fold keeps the anchor's first path as `origin` (in the folded state only, not in any event), because the diff knows the path by the name it had at that commit; a second move is found through it.
- **A folder with no file in it counts as gone.** `git mv` of each file leaves the empty folder behind, and git does not know it.
- **A folder is followed only when every renamed file under it went the same way.** Deleted files are ignored; a split is not followed.
- **The hash of a folder is never compared**; the schema needs a hash, so it is one of the folder's name. The soft "changed" note is for a file anchor without a symbol, and is never written to `FACTS.md` or the log.
- **`fact.unstale` carries `anchors`** when a person answered: the full list the fact has from then on, made fresh (new hash, new commit). This is the one schema change.
- **The form's default is "keep it as it is"**, and an edited text or a filled "Now at" counts as an update anyway. Retire through the form also ends a rule that blocks, with no typed word: the answer is the person's own.
- **The unsolicited stale form does not count** towards the three forms per session.
- **`review` sweeps the anchors again** before asking, so a restored file clears the flag without a form.
- The server's `instructions` string was not changed (1989 of 2000). Claude learns of `anchors` from the parameter's description and of `review` with `stale` from the note at session start.

Open points for the owner:

- The notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md).
- A followed rename does not change the fact's sentence: "In api/ handlers …" then applies in `server/api/`. The form's update is the way to reword it, and it only opens for a fact that is flagged.
- Switching to a branch where an anchored file does not exist flags the fact (one `fact.stale` line in the committed log), and switching back clears it (one `fact.unstale`). Nothing is lost, the log grows.
- A fact saved before M7 has no anchors and is never judged.
- `until-path-gone` lifetimes are not moved by a followed rename.
- A plain `mv` with nothing staged is not followed; the fact is flagged and "Now at" is for that.
- Haiku added no anchor with a symbol in the trial (no rule there asked for one). Playbook step 7.6 has a fallback sentence.
- Kept from M6: "Leave `pricing/` alone" cannot block; a forbidden entry only has to stand in the quote; forbidden text through Bash is seen since 2026-12-08 (see State), by the command's text only; every violation and `allow` is a line in the log.
- Kept from M5: marks of failure are English only; a shell edit is not seen as an edit; nobody confirms the wording of a strong-evidence lesson; later successes of a lesson are not counted; failures in a subagent are not watched.
- Kept from M4: two sessions at once in one checkout; a look-alike costs one more call; `none` to a real contradiction; a replaced fact comes back only by forgetting its replacement; squash merges; `forget` writes source `inferred`.

Not verified in M7:

- The stale form in a live session: how the three fields are drawn, and what an untouched `What now` sends back (the code takes a missing choice as keep).
- Whether Claude reliably calls `review` first when told at session start; one Haiku run did.
- Rename following in a large repository: the diff has the 3 second limit of every git call, and when it fails the fact is flagged, not followed.
- A shallow clone that lacks the anchor's commit: the diff fails, so the fact is flagged when its path is gone.
- Kept from M6: the input shape of MultiEdit and NotebookEdit; models other than Haiku.

Left of M8, for a person:

- Run the playbook M0 to M7 in order on one real project from an empty `.facts/`; the "Last run" table has no report for 7.1 to 7.5.
- Install from the marketplace once (step 8.2): the install line in the README was written from the manifest and the remote's name, and was never run. It also shows whether the settings dialog appears.
- macOS (step 8.3); until then the README says "tested on Linux only".

Kept from earlier sessions, still true:

- The M6 choices (what counts as a violation, lessons never block, the shared count, `block <id>`, one pass per `allow`, forbidden text rules, `forget` on a blocking rule, a replacement does not inherit what was forbidden) are in `DESIGN.md` under "Matchers" and "Blocking".
- The M5 choices (what a check is, evidence in the session folder, the plugin adds a lesson's matchers, the sentence names the passing program, the window of 20 calls, hidden exit codes read from output, `Learned:`) are in `DESIGN.md` under "Lessons from failures".
- The M4 choices (what looks alike, the look-alike answer as an error result, `list` with `history`, the form's `Replaces:` line, the sweep's second look) are in `DESIGN.md` under "Replacing a fact".
- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local`, `Store.delete_local` and `Store.session_file` are for everything under `local/`. Both writers raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- `gate.admit` returns a `Decision`; `context["facts"]` is the current facts, `context["ended"]` the session-only facts that ended and `context["evidence"]` the session's evidence. `render.notice`, `render.fact_line`, `render.ended` and `render.history_line` make every line a person sees.
- The M3 choices (temporary words, the split word list, when a branch counts as merged, the question at session start, "said again", the Holds field) are in `DESIGN.md` under "Lifetime".
- Whether the default of the Holds field is sent back untouched, and whether `resume` keeps the session id, were never looked at; the code depends on neither.
- Runtime is Python; marketplace owner name is Bruce Forte; `source` has the fourth value `system`.
- "remember" and "do not" are directive words; a folder the person named must be a `paths` matcher; `.facts/` is invisible until it holds a fact; the seen-record resets at every SessionStart but `resume`; quote comparison ignores case and backticks.
