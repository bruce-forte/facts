# Decisions and risks

Base `main` at `59f10d8`. Line numbers are at the head of the run branch.

## Bucket 1: confirmed bugs fixed

Each was reproduced before the fix; the numbers are in `verification.md`.

| # | Bug | Root cause | Where | Test | Commit |
| --- | --- | --- | --- | --- | --- |
| 1 | One odd line in the shared log stopped every hook of everyone who pulled it. | `fold` and the renderers indexed fields of lines that were never checked on read. | `solution/facts/store.py:106` (`taken`), `:385` (`events`) | `tests/test_hardening.py` `Taken`, `DamagedLog` | 7d11185, 5e03b26 |
| 2 | A line from the log could make git write a file: `"commit": "--output=<file>"` emptied it at session start. | `anchors[].commit` and `lifetime.at` were passed to git unchecked. | `store.py:89` (`is_commit`), `anchors.py:207`, `lifetime.py:292` | `test_a_line_cannot_make_git_write_a_file`, `test_nothing_from_a_line_reaches_git_as_an_option` | 5e03b26 |
| 3 | A `fact.violated` line that a merge doubled promoted the rule to blocking. | `fold` counted lines, not events. | `store.py:385` | `test_a_line_that_stands_twice_counts_once` | 7d11185, 5e03b26 |
| 4 | After a log whose last line was cut short, the next event was lost with it. | Append did not look at the end of the file. | `store.py:327` (`_put`) | `test_a_last_line_cut_short_does_not_swallow_the_next_event` | 7d11185, 5e03b26 |
| 5 | Six tool calls that broke a rule in one batch all went through; one `allow` pass let three to five through. | Read the count, then write it, in separate processes with nothing between. | `store.py:303` (`locked`), `dispatcher.py:212`, `blocking.py:188` | `tests/test_concurrency.py` | c4c5393 |
| 6 | The record of failed checks kept one to three of six results of a batch. | Read-modify-write of `checks.json` across processes. | `dispatcher.py:234` | `test_what_a_batch_of_commands_did_is_all_counted` | c4c5393 |
| 7 | With `GIT_AUTHOR_NAME` set, every event was refused as holding a secret. | The secret-name pattern matched `auth` inside `author`; the value is the name each event is signed with. | `solution/facts/secrets.py:36` | `test_the_author_name_in_the_environment_is_not_a_secret` | 7d11185 |
| 8 | `Store.append` raised after the event was already in the log, when `FACTS.md` could not be written. The caller then said "not saved". | The derived view was written inside `append` with nothing caught. | `store.py:417` (`write_facts_md`) | `test_an_event_is_written_or_refused_never_both`, `test_a_list_that_cannot_be_read_or_written_does_not_fail_the_append` | 7d11185, 5e03b26 |
| 9 | A `fact.added` line could set fields the fold works out (`changed`, `ended`, `last_violation`), and a renderer raised on them. | `fold` copied the event whole into the state. | `store.py:193` | `test_a_line_cannot_set_what_the_fold_works_out` | 5e03b26 |
| 10 | Two facts that each replace the other both vanished and could not be ended. | The replacement pass had no guard against a circle. | `store.py:235`, `:240` | `test_two_facts_that_replace_each_other_do_not_both_vanish`, `test_three_facts_that_replace_each_other_in_a_circle_do_not_all_vanish` | 5e03b26, fdf0f23 |
| 11 | A fact with an id or a tier the store cannot write about could be listed but never ended; its breach made the PreToolUse hook fail. | Read accepted what write refuses. | `store.py:106` | `test_a_fact_id_the_store_could_not_write_drops_the_line`, `test_a_known_field_of_the_wrong_type_drops_the_line` | 5e03b26, fdf0f23 |
| 12 | Concurrent appends left empty lines in the log, and a failed write left a `.tmp` file in `.facts/`. | Check and write were two steps; no cleanup. | `store.py:327` | `test_long_lines_of_writers_at_the_same_time_are_not_lost_mixed_or_left_empty`, `test_a_list_that_cannot_be_read_or_written_does_not_fail_the_append` | 5e03b26, fdf0f23 |
| 13 | An anchor path outside the project (`/dev/zero`, `../x`) from a log line was read without bound when a stale fact was reviewed, and its hash would have been written to the shared log. | Anchor paths were not checked on read; `_read` trusted the size a device reports. | `store.py:98` (`_anchor`), `anchors.py` (`_read`, `living`), `lifetime.py` (`_in_file`) | `test_a_file_with_no_end_is_not_read_to_the_end`, `test_only_the_unusable_part_of_matchers_and_anchors_is_dropped` | fdf0f23 |
| 14 | A text with half a character pair (from a merged line) stopped `FACTS.md` from being made from then on. | Strict UTF-8 on write. | `store.py:327` | `test_a_list_that_cannot_be_read_or_written_does_not_fail_the_append` | fdf0f23 |

Bugs 13, the fact-id newline case of 11 and the three-fact circle of 10 were found by the second review in code this run had added or left; the lock on the log that waited without end (fixed in fdf0f23, `store.py:251`) was introduced by 5e03b26 and never left the branch.

## Bucket 2: structure only

| # | Change | Where | Commit |
| --- | --- | --- | --- |
| 1 | `Store.read_json`, `Store.read_records` replace six private loaders. | `store.py:447`, `:456` | 51b12a8 |
| 2 | `typed.any_of`, `typed.key`, `typed.clip`, `typed.strings` replace two to six copies each. | `solution/facts/typed.py:47` to `:73` | 51b12a8 |
| 3 | `gate.text_problem` and `gate.TEXT_LENGTH`: the one check of a sentence edited in a form. | `solution/facts/gate.py:23`, `:210` | 51b12a8 |
| 4 | `render.blocks` is the one rule for "this fact blocks"; `store.PROMOTE_AT` the one threshold. | `solution/facts/render.py:13`, `store.py:45` | 51b12a8, 7d11185 |
| 5 | `lessons.advance` is the rule of the record as a step on the state; `observe` loads, steps, saves once. | `solution/facts/lessons.py:231`, `:244` | 51b12a8 |
| 6 | `dispatcher.handle` routes through a table to one function per event. | `solution/facts/dispatcher.py:263` | 51b12a8 |
| 7 | `tests/test_architecture.py`: imports, the one writer, the owner of each event, schema against code. Replaces a regex test. | `tests/test_architecture.py` | 6a77c7d |
| 8 | `make test-fast`. | `Makefile` | 01ba7f5 |
| 9 | `typed.inside` is the one check of a path from the top of the project; `lifetime` and `anchors` each had their own. | `solution/facts/typed.py:73` | fdf0f23 |

Two deltas inside bucket 2, both only for logs the plugin did not write:

- `render.blocks` needs the fact to forbid something. `recall.rank` used to put a fact marked `enforcement: block` first even when it forbade nothing. Such a fact cannot come from `remember` and never stopped a call. One fixture in `tests/test_recall.py` was changed to a rule that forbids a command.
- `blocking.blocks` no longer looks at `violations >= 2` itself: `fold` sets `promoted` from the second breach, and `fold` is the only source of fact states for `decide`.

Wave 3 is not net-negative in lines: `solution/` went +294 / -274. The helpers alone were -19; the docstrings of the seven event functions and the stricter `_load` added the rest.

## Bucket 3: needs a person

Nothing in this run touched auth, billing, data deletion, CI workflows or migrations, so there is no `[needs-human]` commit. These are open:

1. **Behaviour change to confirm: skipped lines.** A log line with a known field of the wrong type, a fact id outside `f-<8 to 32 hex>`, or a tier other than `active` / `pending` is now skipped, counted, and noted in `.facts/local/errors.log` at session start. Before, such a line either crashed the hooks or produced a fact that could not be ended. If a later version of the plugin adds a tier or changes the id format, older installs will not show those facts. Recommended: keep; say so in `docs/DESIGN.md` next to the schema.
2. **Behaviour change to confirm: the lock gives up after four seconds.** A step that cannot have `.facts/local/lock` in that time runs without it, so the old race is possible again in that one case; it is noted in `errors.log`. The second review reproduced it with a holder that kept the lock for six seconds: 0 of 6 calls denied. It also measured a batch of 24 breaching calls on a log of 20000 events at 4.7 s for the slowest hook, still correct. The other choice is to deny the call when the lock cannot be had. Recommended: keep (the plugin never stops work), unless you would rather fail closed for rules that block. Every Bash and edit PostToolUse takes the lock, so a stuck holder costs each of them four seconds until it is gone.
3. **Not changed: a second live session in the same checkout.** `SessionStart` runs `clear_sessions(keep=session)`, which deletes the other session's typed prompts and passes; its next `remember` then fails the quote check. It reads as a deliberate choice (session data is short-lived and `SessionEnd` is not guaranteed). Recommended: decide whether two terminals in one checkout should work; if yes, delete only session folders older than a day.
4. **Not changed: `server._settle` writes `fact.added` (pending) and then `fact.confirmed`.** If the second append fails, the fact stays pending and nothing lists it. It needs a failing disk or a schema fault between two appends. Recommended: write one `fact.added` with tier `active` and the person's source instead of two events, if the two-event record is not needed for the history.
5. **Not changed: two MCP servers** (two sessions) can each save the same fact, since the duplicate check and the append are separate steps across processes. Recommended: leave; `list` shows both and `forget` ends one.
6. **Not done: formal models.** No TLA+ or Lean was added. Neither tool is installed, and the repo's rules allow one pinned download for development only. The races are tested on real processes and the fold over every short history. Recommended: leave as it is for a plugin of this size; if wanted, the flow worth a TLA+ model is breach counting with the lock timeout.
7. **Not done: docs.** `docs/ARCHITECTURE.md` and `docs/DESIGN.md` do not yet mention the lock, the read check or `make test-fast`. Nothing in them became false. Recommended: three sentences under "One writer" and the Makefile list, after merge.
8. **Not done: the rebuild of `FACTS.md` between the two appends of a promotion** (`fact.violated`, then `fact.promoted`) folds the log once more than needed while the lock is held. Only matters for very large logs.
9. **`./check` was not run** on the branch; run `make check` after merging.
