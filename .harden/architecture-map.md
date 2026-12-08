# Architecture map: the Python of `solution/`

Scope of this run: `solution/facts/*.py` (about 4500 lines, standard library only, Python 3.9+, POSIX).
Base: `main` at `59f10d8`. Updated after the second review.

## 1. What is live

Everything in `solution/facts/` is live: the plugin has no flags and no dormant paths.

| Rank | Part | Why it matters |
| --- | --- | --- |
| 1 | `store.py`: the log `events.jsonl`, `fold`, the one writer | Every hook and every tool reads the fold. The log is shared by git, so its lines come from other machines. A fault here stops the plugin for the whole team. |
| 2 | `dispatcher.py` + `blocking.py`: PreToolUse | Runs before every tool call and can deny it. One process per call; a batch of calls runs them together. |
| 3 | `server.py` + `gate.py`: `remember`, `forget`, `review` | Decides what is stored. One long-lived process; serial. |
| 4 | `lifetime.py`, `anchors.py`: sweeps at session start | Write `fact.expired`, `fact.stale`, `fact.anchor_moved`; call git with values from the log. |
| 5 | `lessons.py`: PostToolUse record | Per-session record, read-modify-write on every Bash call and edit. |
| 6 | `recall.py`, `render.py`, `typed.py`, `secrets.py`, `pending.py`, `settings.py` | Pure or nearly pure helpers. |

`solution/vendor/fastjsonschema` is third-party and was not touched.

## 2. Persisted state and who writes it

| State | Where | Owner (writer) | Readers |
| --- | --- | --- | --- |
| Fact status (`active`, `pending`, `retired`, `expired`, `superseded`), `violations`, `promoted`, `stale` | derived by `store.fold` from `.facts/events.jsonl`; never stored | `store.fold` is the only place a status is computed | everything |
| Events | `.facts/events.jsonl`, append-only | `Store.append` only. Which module writes which event type is the `WRITERS` table in `tests/test_architecture.py` | `Store.events` -> `store.taken` |
| `FACTS.md` | `.facts/FACTS.md` | `Store.write_facts_md` (derived view) | people |
| Turn state `{word, strong, called, reminded}` | `.facts/local/session/<id>/turn.json` | `dispatcher` | `dispatcher` |
| Passes (`allow <id>`) | `.../session/<id>/passes.json` | `blocking` | `blocking` |
| Record of failed checks | `.../session/<id>/checks.json` | `lessons.observe` (rule: pure `lessons.advance`) | `lessons`, `server` |
| Typed prompts, call notes | `.../session/<id>/prompts.jsonl`, `call-*` | `gate` | `gate`, `server` |
| Waiting and declined remarks, forms shown | `.facts/local/pending.jsonl`, `declined.jsonl`, `session/<id>/forms` | `pending` | `server`, `dispatcher` |
| Questions asked today | `.facts/local/asked.json` | `lifetime.due` | `lifetime` |
| Checkout lock | `.facts/local/lock` | `Store.locked` | hooks |

All file writes go through `Store._write` (secret check first). Kept by `test_only_the_store_writes_files_or_starts_a_program`.

## 3. Duplicated flows found (state at base)

| Duplicate | Copies at base | Now |
| --- | --- | --- |
| "read a local JSON file, tolerate garbage" | `dispatcher._turn`, `blocking._passes`, `lifetime.due`, `lessons._load`, `pending._lines`, `gate.prompts` | `Store.read_json`, `Store.read_records` |
| word-boundary pattern builder `_any_of` | `gate`, `lifetime` | `typed.any_of` |
| "same text" key `normalise(x).rstrip(".")` | `gate` x3, `server` x2, `pending` | `typed.key` |
| clip with ellipsis | `server._clip`, `blocking._clip` | `typed.clip` |
| walk every string of a JSON value | `store._strings`, `lessons._output` | `typed.strings` |
| edited-sentence check (200 chars, one sentence) | `server._settle`, `server._settle_stale` | `gate.text_problem`, `gate.TEXT_LENGTH` |
| "this fact blocks" | `blocking.blocks`, `recall._hard`, inline in `render.fact_line` | `render.blocks` |
| promotion threshold `2` | `store.fold`, `blocking.THRESHOLD` | `store.PROMOTE_AT` |
| relative-path check | `lifetime._relative`, `anchors._relative`, inline in `gate.check_matchers` | `typed.inside`; `anchors._relative` adds that `.facts` is excluded. The inline one in `gate.check_matchers` is left: its message names the pattern. |

Coupled flags: `lessons.observe` carried `failed`, `sure`, `masked`, `masked_line`, `pair` through 90 lines with five save points. Now a pure `advance(state, ...)` with one load and one save around it. The flags themselves remain; they are local to one function and covered by property tests.

`dispatcher.handle` was one 120-line `if` ladder over the event name. Now one function per event and a table.

## 4. Concurrency and data-integrity hotspots

| Hotspot | State at base | Now |
| --- | --- | --- |
| Breach counting in PreToolUse: read `violations`, then append `fact.violated` | Check-then-act across processes. A batch of 6 breaching calls all went through. | Under `Store.locked()`, breaches recomputed inside the lock. |
| `allow` pass: read `passes.json`, let through, write it back | 3 to 5 calls of a batch went through on one pass. | Same lock. |
| `checks.json` read-modify-write | 1 to 3 of 6 concurrent results kept. | Same lock. |
| Append to `events.jsonl` | Buffered `open("a")`; a cut last line swallowed the next event (both lost). | One `os.write` on `O_APPEND` under `flock`, newline repair. |
| `Store.append` then `write_facts_md` | An error in the derived view was raised after the event was written, against the documented contract. | `write_facts_md` never raises; it notes the error. |
| Lines from other machines | One odd line raised in `fold` or a renderer and stopped every hook. A doubled `fact.violated` promoted a rule. | `store.taken` on read; raw-line dedupe. |
| Values from the log passed to git | `anchors[].commit` and `lifetime.at` reached `git diff` / `git merge-base` unchecked: option injection (`--output=<file>` truncates a file). | Checked on read and at the call sites (`Store.is_commit`). |
| `clear_sessions(keep=session)` at SessionStart | Deletes the session data of a second live session in the same checkout (its typed prompts, passes). | Not changed: a product decision. See bucket 3. |
| Two MCP servers (two sessions in one checkout) saving the same fact | Duplicate check in `gate.admit` is check-then-act across processes. | Not changed: low impact, see bucket 3. |
| Clocks | `ts` is UTC to the second; `fold` orders by `ts`, then file order. A teammate's skewed clock can reorder a retire and a confirm. `until-date` and "asked today" use the local date. | Not changed; `fold` sets up facts before anything that refers to them, so a skewed event is never dropped. |

## 5. Stuck states for the person

| State | At base | Now |
| --- | --- | --- |
| Plugin silently dead after a pull (bad line) | yes | no; skipped lines are counted and noted in `errors.log` at session start |
| Rule that blocks after a merge doubled a line | yes | no |
| Fact that can be neither seen nor ended (bad id, unknown tier, two facts replacing each other) | yes | such a line is skipped; the cycle is broken in `fold` |
| A pending fact whose `fact.confirmed` failed to write | possible (two appends in `server._settle`) | not changed; see bucket 3 |

## 6. Tests and CI

- No CI in the repo. `make check` runs the tests on the system Python and on 3.9, then `./check`.
- 303 tests, 40 s at base; nearly all of it is starting `sh run.sh` processes. No sleeps.
- Now 343 tests; `make test-fast` runs the files side by side in 9 s.
- No TLA+, Lean or Hypothesis on this machine, and the repo's rule is standard library only with no network call. Formal models were not added; see `verification.md` and bucket 3.
