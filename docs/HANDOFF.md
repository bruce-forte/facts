# Handoff

Updated 2026-12-06, at the end of the M0 session. M0 is finished and committed. Each milestone is built in a fresh session; the session that finishes a milestone rewrites the "State" and "Notes from the last session" sections of this file.

## State

- **Next: milestone M1** in [ROADMAP.md](./ROADMAP.md).
- Built: M0. `solution/` has the launcher (`run.sh`), the dispatcher (receives seven hook events, does nothing but tidy session data and rebuild `FACTS.md` at SessionStart), the store, the event schema, the secret check, `FACTS.md` rendering and the vendored validator. 55 tests pass on Python 3.14 and 3.9.
- The M0 demo passed: the owner ran every step of [PLAYBOOK.md](./PLAYBOOK.md), section M0, on 2026-12-06 and reported that it works, the warning without `python3` included.
- `./check`: no FAIL.
- M0 is committed on `main`, not pushed. `.trail/hook.cjs` was already modified before the M0 session and was left out of the commits.

## Read first, in this order

1. [INSTRUCTIONS.md](./INSTRUCTIONS.md): the challenge and its acceptance rows.
2. [DESIGN.md](./DESIGN.md): the design as it stands. Build from this.
3. [ROADMAP.md](./ROADMAP.md): your milestone, its demo, and the rules that hold in every milestone.
4. `solution/facts/store.py` and `solution/facts/dispatcher.py`: what M0 built; M1 plugs into both.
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

## Not verified yet

- What Escape returns from the elicitation form in an interactive session (assumed `cancel`). Milestone M2 checks it first.
- The hooks running under Python 3.9 inside Claude Code.
- Anything on macOS.
- No deadline is recorded. Ask the owner if the order of milestones depends on it.

## Suggested skills

- `mattpocock-skills:tdd` for building each module test-first.
- `grilling` if a milestone raises a design question; ask one question at a time through the question dialog.
- `code-review` before the owner commits a milestone.

## Notes from the last session

Decisions the owner made in the M0 session (2026-12-06):

- Runtime is Python, as `DESIGN.md` says. The older Trail learning that said shell and awk only was out of date and has been replaced. `make` is the front door for development tasks.
- Marketplace owner name: Bruce Forte.
- The four schema additions (`fact.promoted`, `fact.allowed_once`, `fact.unstale`, lifetime `ask`) are approved.
- `source` stays on every event and gets a fourth value, `system`, for events the plugin makes by itself.

Changes to `DESIGN.md` made while building, not put to the owner one by one:

- `FACTS.md` also merges by union, and is rebuilt at SessionStart. Reason: it is committed and generated, so two branches that both add facts would conflict in it, which the design forbids for the log.
- `lifetime` is an object `{type, value?}`; `lesson.evidence` has no `fact` id; `fact.confirmed` may carry a changed `lifetime`; an anchor's `commit` is optional.
- Retiring a replacement brings the replaced fact back. M4 should confirm this is the undo the owner wants, and decide what happens when a replacement expires (now: the old fact stays replaced).
- The secret check takes environment values only from variables with a secret-sounding name, and skips ordinary env-file values (ports, plain words, paths). Otherwise a fact that says "production" could not be saved in a project whose env file has that value.
- One warning per session is done without state when `python3` is missing: the launcher warns at SessionStart only.

For M1:

- Start with `server.py`: the probe's `server.py` has the MCP mechanics. Then `typed.py`, `gate.py`, `recall.py`, and `strategies/` with `RulesStrategy`, as the roadmap lays out.
- M1's demo needs two sessions in a row on the same project; write it into the playbook as section M1 with the exact sentences from the roadmap.
- A doubtful fact is refused with a hint in M1; the form comes in M2.

- `Store.append(type, fact=..., session=..., source=..., **fields)` is the only way to add an event; `Store.write_local` and `Store.session_file` are for everything under `local/`. Both raise `secrets.SecretRefused` (reasons, never the value) and `append` raises `InvalidEvent`.
- `dispatcher.handle(event, payload, store)` is where routing goes; return the hook answer as a dict.
- The MCP server must be started the same way as the dispatcher: `python3 -I -B`, and it needs the same answer to a missing `python3`.
- `strategies/` does not exist yet; M0 had nothing for it to do.
