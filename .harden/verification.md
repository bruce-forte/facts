# Verification

Every number here comes from a command run in this session, in the worktree. Python 3.14.4 is the system Python; 3.9 is run through `uv run --no-project --python 3.9`.

## Baseline (59f10d8)

| Command | Result |
| --- | --- |
| `python3 -B -m unittest discover -s tests` | 303 tests, OK, 40.1 s |

## Wave 1: the store's boundary (7d11185, then 5e03b26 after review)

Probe before the fix (`dispatcher.handle("SessionStart")` on a log with one extra line, and direct store calls):

| Case | Before | After |
| --- | --- | --- |
| line `{"type":"fact.added"}` | `KeyError 'fact'` | skipped |
| line with `"ts": 5` | `TypeError` in the sort | skipped |
| `fact.retired` with no `ts` | `KeyError 'ts'` | skipped |
| `fact.added` with no `kind` | `KeyError 'kind'` | skipped |
| a `fact.violated` line doubled | violations 2, promoted | violations 1, not promoted |
| log without a final newline, then one append | both facts lost | both read |
| `GIT_AUTHOR_NAME=Test Person` in the environment | every append raises `SecretRefused` | appended |
| `FACTS.md` cannot be written | `append` raises, event is in the log | no raise, error noted |

Of 3000 random damaged logs, 1479 raised somewhere in `fold` or the renderers without the read check.

| Command | Result |
| --- | --- |
| `python3 -B -m unittest discover -s tests` at 7d11185 | 312 tests, OK, 39.8 s |
| same on Python 3.9 | 312 tests, OK, 40.5 s |
| `python3 -B -m unittest discover -s tests` at 5e03b26 | 333 tests, OK, 41.8 s |
| same on Python 3.9 | 333 tests, OK, 44.1 s |
| mutation run: 20 planted bugs in `store.py` and `secrets.py`, each against `tests/test_hardening.py` | 20 killed, 0 survived |

The 20 mutants: derived keys kept; fact id unchecked; tier unchecked; `always` unchecked; anchor commit unchecked; anchor path not required; lifetime types unchecked; `lifetime.at` kept; evidence unchecked; `fact.anchor_moved` needing nothing; null not dropped; matcher junk kept; dedupe off; `RecursionError` uncaught; strict decode; `write_facts_md` raising; cycle guard off; newline repair off; `.tmp` left behind; `auth` matching `author`.

Counts in `tests/test_hardening.py`: 7380 histories of one fact (every order of up to four of nine event types), 300 shuffled logs, 400 damaged logs of which 100 go through four hook events and the `list` and `forget` tools.

## Wave 2: calls made at the same time (c4c5393)

`tests/test_concurrency.py` starts six hook processes, writes each its input, and only then waits.

| Case | Before the lock (3 runs) | After |
| --- | --- | --- |
| six breaching calls, rule never broken before: calls denied | 0, 0, 0 of 6 (want 5) | 5 |
| six breaching calls on one `allow` pass: calls denied | 3, 1, 3 of 6 (want 5) | 5 |
| six failed commands: results kept in `checks.json` | 1, 2, 3 of 6 | 6 |

| Command | Result |
| --- | --- |
| `test_concurrency.py`, 15 runs in a row after the fix | 15 OK |
| lock and unlock, 200 times in one process | 0.013 ms each |
| PostToolUse then SessionEnd in a project with no facts | `.facts/` is gone again |
| `python3 -B -m unittest discover -s tests` | 317 tests, OK, 42.6 s |
| same on Python 3.9 | 317 tests, OK, 44.6 s |

Slip, put right: the first commit of this wave was made with one new test failing, because the command chain took the exit code of `tail`. The failing test was wrong (it sat in a class whose setup saves a fact), not the code. The commit was amended before anything was built on it; `c4c5393` passes on its own.

## Wave 3: shared helpers and the pure step (51b12a8)

| Command | Result |
| --- | --- |
| `uvx pyflakes solution/facts` | no undefined name; one unused import, which was there before, removed |
| `python3 -B -m unittest discover -s tests` | 321 tests, OK, 41.9 s |
| same on Python 3.9 | 321 tests, OK, 43.0 s |
| planted bug in `lessons.advance` (an edit before a pass counted as strong evidence) | caught by `test_after_an_edit_no_pass_is_strong_evidence` |
| reach of the random runs: 200 runs of 60 steps | 554 nudges, 719 pieces of evidence, 255 strong |

One existing test was changed: `tests/test_recall.py`, the "hard rule" fixture now forbids a command, because "blocks" has one meaning now (see bucket 2).

## Wave 4: ratchets and test time (6a77c7d, 01ba7f5)

| Command | Result |
| --- | --- |
| six planted violations (an import outside the table, a file write in `gate.py`, an event written from `recall.py`, a changed text limit, an event no longer folded, a lifetime type the schema lacks) | each failed its test in `tests/test_architecture.py` |
| `python3 -B -m unittest discover -s tests` | 338 tests, OK, 45.5 s |
| `make test-fast` | 19 files OK, 9.2 s |
| `make test-fast PYTHON=false` | exit 2 |

Ratchet baselines (new; nothing existed before): modules that write files or start a program besides the store: 0. Import edges: 27, in the `IMPORTS` table. Event types with a writer outside the `WRITERS` table: 0. Schema-to-code disagreements: 0.

## After the second review (fdf0f23)

| Command | Result |
| --- | --- |
| `python3 -B -m unittest discover -s tests` | 343 tests, OK, 43.2 s |
| same on Python 3.9 | 343 tests, OK, 45.3 s |
| `tests/test_concurrency.py`, 8 runs in a row | 8 OK |
| mutation run: 11 planted bugs against `test_hardening.py` and `test_concurrency.py` | 10 killed, 1 survived |

Killed: fact id matched with `match`; commit matched with `match`; circle walk replaced by the two-fact guard; anchor path outside the project kept; newline repair off; append lock waiting without end (the run hung and was stopped by its timeout); lock timeout not noted; appends not taking turns; unbounded file read; strict UTF-8 on write.

Survived: an append written in 4096-byte pieces. It is harmless while appends take turns under the lock on the file, and taking the turns away is caught, so the two together are covered; the single `os.write` is not tested by itself.

The second review also ran, on its own exports: old against new `lessons` record over 300 random runs of 60 tool calls (identical nudges and state), 54 hook calls over every event type against base (identical output), and 4500 damaged logs through eight hooks and ten tool calls (nothing raised).

## Not run

- `./check` and `claude plugin validate`: not run. `./check` reads the work log and the README of the hand-in, which this branch does not change; run `make check` after merging.
- TLA+ (TLC) and Lean 4: not installed here, and adding them needs a download, which the repo allows for one pinned development dependency only. No model was written. The two races a model would cover are tested on the real processes instead (wave 2), and the fold's rules are checked over every short history in Python (wave 1).
- Hypothesis: not installed. The property tests use `random.Random` with a fixed seed.
- The plugin inside a running Claude Code: not run. The hook tests start `sh run.sh` the way Claude Code does, but no live session was driven.
- macOS: not run. `fcntl.flock` and `os.pread` are used; both exist there.
