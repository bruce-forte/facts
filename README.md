# facts: a project memory for Claude Code

A Claude Code plugin that keeps a project's facts: decisions, rules and lessons, each with who said it, when and why. It is meant to bring a fact back only where it applies, end it when its condition is met, notice when the code it refers to moved, and block an action when a rule keeps being broken.

It is an entry for the "Never say it twice" challenge. The brief is in [docs/INSTRUCTIONS.md](docs/INSTRUCTIONS.md), the architecture, with diagrams of the parts and of each workflow, in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), the design rules in [docs/DESIGN.md](docs/DESIGN.md), the build order in [docs/ROADMAP.md](docs/ROADMAP.md).

## What it does

All six jobs of the brief are built. Tested on Linux only, with Claude Code 2.1 and Python 3.14 and 3.9; macOS was not tried (see "What it needs"). A three-minute walk through all of it, on a small TodoMVC project, is in [docs/DEMO.md](docs/DEMO.md); the step-by-step test of each feature is in [docs/PLAYBOOK.md](docs/PLAYBOOK.md).

- **Remembering.** When you state a lasting rule or decision in your own words ("we use pnpm, never npm"), Claude saves it through the plugin's `remember` tool and shows a one-line notice with an undo. The plugin checks the quote against what you typed in the session: words you did not type, pasted text and anything a subagent says are refused.
- **Bringing back.** In a later session the fact returns by itself, with who said it, when and why: always-on facts at session start, the others when your request, a file or a command matches. A rule about `api/` comes up when work touches `api/` and nowhere else. Each fact is shown once per session, at most two per event.
- **Asking.** `/facts:list` shows every fact that holds, with who, when, why and its id; `/facts:list tests` narrows it, `/facts:list history` shows what was replaced or ended. "What do you know about tests?" and "forget the pnpm rule" work in plain language too. The list for people is `.facts/FACTS.md`.

- **Keeping non-facts out.** A clear rule ("always", "never", "we use", …) is saved at once. A remark that may not be meant to last ("I think it would be nicer if …") opens a small form with your words, an editable text and an optional why: accept saves it, decline drops it for good, Escape keeps it for later. `/facts:review` goes through what waits. At most three such forms open per session. What waits or was declined stays on your machine, in `.facts/local/`.

- **Rules that end.** "Use port 3001 for now" holds for the session and is gone in the next one. "Leave `pricing/` alone until the `redesign` branch is merged" holds until local git shows the merge. A fact can also end after a date, when a branch is deleted, or when a path or a text is gone. Each session start ends what is over and says so in one line. A condition the plugin cannot check ("until the vendor answers") becomes a question at session start, once a day. A squash merge is not seen by local git: end such a rule with "forget …".

- **Replacing, not contradicting.** After "we use pnpm", say "we moved to bun": the new fact takes the place of the old one, and the notice names both. Before anything is saved the plugin compares it with the facts that hold; if one looks alike, Claude has to say whether the new fact replaces it or stands beside it. `.facts/FACTS.md` lists only what holds now, one line each. The old fact stays in the log, and "what did we use before?" shows it with what replaced it. "Forget the bun rule" is the undo: the pnpm rule holds again. A replacement "for now" gives the old rule back when it ends.

- **Lessons from failures.** The plugin watches which check fails and what then passes: `npm test` fails, `make test` works. Claude is then nudged to record a lesson, and the next session runs `make test` first. When the check passed with no file edited in between, the lesson is saved at once with a `Learned:` notice and an undo; after edits, which is most often an ordinary bug fix, you are asked in the form; so you are when Claude ran the failing command and the working one in a single shell line, because only the order of the output then tells them apart. Only the two commands are kept, never their output. A lesson is in Claude's words, not yours: the log marks it as `evidence` and points at what was seen.

- **From reminder to block.** When you name what must not happen ("never npm", "never use console.log in `web/`"), the rule carries it as forbidden: a command, or a text in what Claude writes to a file. The first call that breaks the rule goes through with a reminder; the second, in any session, is stopped before it runs, and so is every later one. The message says what was stopped, the rule, who added it, when and why, and how to lift it. Only you can: type `allow f-…` (the rule's id) for one call, or ask to forget the rule. Type `block f-…` to make a rule stop the first breach too. Both phrases are read from what you type, never taken from Claude. A rule that names nothing forbidden, and every lesson, can remind but never block. A shell command that writes the text (`sed -i`, a script, `>`) counts like an edit.

- **Noticing that the code moved.** A rule about a folder or a file is tied to it, and Claude can tie a rule to a name in a file as well (the `dev` target of the Makefile). When git shows that the path was renamed, the rule follows by itself and says so in one line. When the path, or the name, is gone, the rule is marked "may be out of date", still brought up with that warning, and a form asks you once a day: update it (new wording, new place), retire it, or keep it as it is. A file that only changed never asks; the rule then carries a short note when it is shown. A move that git does not know of (a plain `mv` with nothing staged) is not followed: the form's "Now at" field is for that.

## Install

```
/plugin marketplace add bruce-forte/facts
/plugin install facts@facts
```

or in one step: `/plugin install facts --marketplace bruce-forte/facts`. Then start a new session. Nothing else is set up: the first fact creates `.facts/` in the project.

From a shell, and for one project only (written to that project's `.claude/settings.json` by Claude Code, so the team gets it with the repository):

```
claude plugin marketplace add bruce-forte/facts --scope project
claude plugin install facts@facts --scope project
```

After the plugin was updated: `claude plugin marketplace update facts`, then install again.

To try it from a clone without installing: `./try-plugin ~/some-project`.

## Commands

| Command | What it does |
| :- | :- |
| `/facts:list [topic \| history]` | the facts that hold, or what was replaced or ended |
| `/facts:review` | one form for each fact that may be out of date and each remark kept for later |
| `allow f-…` | typed by you: lets the next call past a blocking rule, once |
| `block f-…` | typed by you: the rule stops the first breach too |

Everything else is plain language: state a rule, "forget the pnpm rule", "what did we use before?".

## Limits

- A rule can only block what it names: a command, or a text written to a file. "Leave `pricing/` alone" is brought up where it applies, but cannot be enforced.
- A shell command is judged by its text, not by what it does: one that holds a forbidden text, names a file the rule covers and can write is stopped, even when it would only mention the text; one that builds the text from pieces is not seen. Looking (`grep`, `cat`) is never stopped.
- A squash merge and a plain `mv` are not seen through local git: the rule is then ended or moved by you ("forget …", the form).
- A name in a file is searched as a whole word, with no parser: a name that is gone as a function but still stands in a comment is not noticed.
- Marks of a failed check are read in English only.
- Interactive sessions only: the forms need a person.

## Setting

One, asked for when the plugin is installed (change it later with `/plugin configure`): what happens when you state a rule and give no reason.

| Value | What happens |
| :- | :- |
| `save` (default) | the rule is saved without a question |
| `ask` | the rule is saved, and Claude asks you why once; your answer is added to the fact |
| `form` | the form opens before the rule is saved, so you can fill in the why |

## What it needs

- Linux or macOS, in an interactive Claude Code session. It was tested on Linux only; on macOS it is written to work (plain `sh`, standard library Python) but was never run.
- `python3`, version 3.9 or newer, on the PATH. On macOS the Command Line Tools provide it.
- `git`, for who said a fact, branch conditions and renames. Without it facts are still kept; those checks do nothing.

Nothing is installed or downloaded. If `python3` is missing or the plugin fails, it shows one warning and Claude Code carries on without it; the plugin never stops your work because of its own fault.

## What it writes, and where

Only inside `.facts/` at the top of your project. It never touches `CLAUDE.md`, `.claude/` or anything else, and it writes nothing into its own folder.

| File | What | In git |
| :- | :- | :- |
| `.facts/events.jsonl` | the log: one line per event (a fact added, confirmed, retired, expired, …). Append-only. | commit it |
| `.facts/FACTS.md` | the current facts, one line each, for people. Generated from the log; do not edit. | commit it |
| `.facts/.gitattributes` | makes the two files above merge by union, so two branches that both add facts do not conflict | commit it |
| `.facts/.gitignore` | ignores `local/` | commit it |
| `.facts/local/` | this checkout only: `errors.log`; `pending.jsonl`, the remarks that wait for your yes or no; `asked.json`, the day each open question was last put to you; `declined.jsonl`, hashes of the remarks you said no to (not their text); and per-session data in `session/<id>/` (what you typed in the session, which facts were already shown, how many forms were opened, which checks failed and passed: the commands, not their output; an `allow` you typed and did not use yet), deleted at session end and at the next start | ignored |

What you type is kept for the length of the session only, so that a quote can be checked against it. Until the first fact is saved, git does not see `.facts/` at all (its `.gitignore` then ignores everything in it), and a session in which nothing was saved and nothing waits removes the folder again when it ends.

Every event records who (`git config user.name`, or the OS user name; never an email), when, on which branch and in which session.

### Secrets

Everything the plugin writes goes through one function, which first checks the text for secrets: values from the project's env files, values of environment variables whose name says they are secret, known key shapes, and long random strings. On a hit nothing is written. The check is a guard, not a proof: an unusual secret that looks like ordinary words can pass it.

## Network calls

None. The plugin makes no network call, sends no telemetry and checks for no updates. Its git commands are local ones (`config`, `rev-parse`, `symbolic-ref`, `show-ref`, `for-each-ref`, `merge-base`, `diff`, `ls-files`, `grep`); it never fetches or pushes. The only network call in this repository is a development task, `make vendor`, which downloads the pinned validator again; it is not part of the plugin and never runs for a user.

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
