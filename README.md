# facts: a project memory for Claude Code

A Claude Code plugin that keeps a project's facts: decisions, rules and lessons, each with who said it, when and why. It is meant to bring a fact back only where it applies, end it when its condition is met, notice when the code it refers to moved, and block an action when a rule keeps being broken.

It is an entry for the "Never say it twice" challenge. The brief is in [docs/INSTRUCTIONS.md](docs/INSTRUCTIONS.md), the design in [docs/DESIGN.md](docs/DESIGN.md), the build order in [docs/ROADMAP.md](docs/ROADMAP.md).

## Status

Work in progress. Built so far (milestones M0 and M1):

- **Remembering.** When you state a lasting rule or decision in your own words ("we use pnpm, never npm"), Claude saves it through the plugin's `remember` tool and shows a one-line notice with an undo. The plugin checks the quote against what you typed in the session: words you did not type, pasted text and anything a subagent says are refused.
- **Bringing back.** In a later session the fact returns by itself, with who said it, when and why: always-on facts at session start, the others when your request, a file or a command matches. A rule about `api/` comes up when work touches `api/` and nowhere else. Each fact is shown once per session, at most two per event.
- **Asking.** "What do you know about tests?" and "forget the pnpm rule" work in plain language. The list for people is `.facts/FACTS.md`.

Not built yet: a form for doubtful remarks (now they are refused), rules that end by themselves (a remark with "for now" or "until" is not saved yet), replacing a fact, lessons from failures, blocking, and noticing that code moved.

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
| `.facts/local/` | this checkout only: `errors.log`, and per-session data in `session/<id>/` (what you typed in the session, which facts were already shown), deleted at session end and at the next start | ignored |

What you type is kept for the length of the session only, so that a quote can be checked against it. Until the first fact is saved, git does not see `.facts/` at all (its `.gitignore` then ignores everything in it), and a session in which nothing was saved removes the folder again when it ends.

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
