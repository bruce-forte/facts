# facts: a project memory for Claude Code

A Claude Code plugin that keeps a project's facts: decisions, rules and lessons, each with who said it, when and why. It is meant to bring a fact back only where it applies, end it when its condition is met, notice when the code it refers to moved, and block an action when a rule keeps being broken.

It is an entry for the "Never say it twice" challenge. The brief is in [docs/INSTRUCTIONS.md](docs/INSTRUCTIONS.md), the design in [docs/DESIGN.md](docs/DESIGN.md), the build order in [docs/ROADMAP.md](docs/ROADMAP.md).

## Status

Work in progress. Built so far (milestone M0): the skeleton and the safety rails. The plugin loads, receives every hook event and does nothing with it yet. The store, the event format and the secret check exist and are tested, but nothing calls them in a session, so **the plugin does not remember anything yet**. Remembering and recall come with milestone M1.

## Install

```
/plugin marketplace add <owner>/<repo>
/plugin install facts
```

To try it from a clone without installing: `./try-plugin ~/some-project`.

## What it needs

- Linux or macOS, in an interactive Claude Code session.
- `python3`, version 3.9 or newer, on the PATH. On macOS the Command Line Tools provide it.

Nothing is installed or downloaded. If `python3` is missing or the plugin fails, it shows one warning and Claude Code carries on without it; the plugin never stops your work because of its own fault.

## What it writes, and where

Only inside `.facts/` at the top of your project. It never touches `CLAUDE.md`, `.claude/` or anything else, and it writes nothing into its own folder.

| File | What | In git |
| :- | :- | :- |
| `.facts/events.jsonl` | the log: one line per event (a fact added, confirmed, retired, expired, …). Append-only. | commit it |
| `.facts/FACTS.md` | the current facts, one line each, for people. Generated from the log; do not edit. | commit it |
| `.facts/.gitattributes` | makes the two files above merge by union, so two branches that both add facts do not conflict | commit it |
| `.facts/.gitignore` | ignores `local/` | commit it |
| `.facts/local/` | this checkout only: per-session data (deleted at session end and at the next start) and `errors.log` | ignored |

Until the first fact is saved or the first error is logged, `.facts/` is not created.

Every event records who (`git config user.name`, or the OS user name; never an email), when, on which branch and in which session.

### Secrets

Everything the plugin writes goes through one function, which first checks the text for secrets: values from the project's env files, values of environment variables whose name says they are secret, known key shapes, and long random strings. On a hit nothing is written. The check is a guard, not a proof: an unusual secret that looks like ordinary words can pass it.

## Network calls

None. The plugin makes no network call, sends no telemetry and checks for no updates.

## Third-party code

`solution/vendor/fastjsonschema/` is [fastjsonschema](https://github.com/horejsek/python-fastjsonschema) 2.21.2, unchanged, pure Python, BSD 3-Clause; its licence text is in that folder. It checks every event against `solution/facts/schema/events.schema.json` before it is written. The version is pinned because newer ones do not run on Python 3.9.

## Credit

Several design choices (union merge of the log, when to call a fact stale, the recall budget) follow lessons from studying Trail. No code or tables were copied from it.

## Development

```
make            list of tasks
make test       tests on the system Python
make test39     tests on Python 3.9 (needs uv)
make check      both, then ./check
make try P=~/some-project
```

Plugin code is in `solution/`, tests in `tests/` (standard library `unittest`), the work log in `.worklog/`.
