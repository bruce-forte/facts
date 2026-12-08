# Design of the `facts` plugin

The design as it stands on 2026-12-06, with every later amendment folded in. Read this before building. It says what was decided, not why; the reasons and the evidence are in [research/ideas-vs-requirements.md](./research/ideas-vs-requirements.md) and the files it links. The build order is in [ROADMAP.md](./ROADMAP.md); how the parts fit together, with diagrams, is in [ARCHITECTURE.md](./ARCHITECTURE.md). If this file and a research file disagree, this file is the newer one.

All milestones, M0 to M8, are built: the launcher, the dispatcher, the store, the event schema, the secret check, the MCP server with `remember`, `list`, `forget` and `review`, the quote check, recall, the form for doubtful remarks, the pending list, the capture nudge, the one setting, lifetimes, the sweep that ends facts at session start, replacing a fact with look-alikes and `supersedes`, lessons from a check that failed and then passed, the block of a rule that was broken twice, anchors with rename following and the form for a fact whose code is gone, and the `/facts:list` command. The MVP is done; what was put off is under "After the MVP" in the roadmap. Parts marked "verified" were checked in a running Claude Code 2.1.337 on Linux ([research/prototype-results.md](./research/prototype-results.md)); the rest is design.

## What it is

A Claude Code plugin that keeps a project's facts: decisions, rules and lessons, each with who said it, when and why. It brings a fact back only where it applies, ends it when its condition is met, notices when the code it refers to moved, and blocks an action the second time it breaks a rule.

Constraints:

- Interactive sessions only. Dialogs may be relied on.
- Linux and macOS. Python 3, written for 3.9, standard library plus vendored pure-Python packages. No compiled code, no install step.
- No network calls.
- Nothing that holds a secret is ever written to disk.
- The plugin writes only inside `.facts/` in the user's project. It never touches `CLAUDE.md` or `.claude/`.

## Parts

```
hook event -> run.sh -> dispatcher -> strategies -> inject context, or deny
Claude -> MCP server (remember, list, forget, review) -> gate -> store
store: one write function -> secret check -> schema check -> .facts/
```

- **Launcher** (`run.sh <event>`, started with `sh`): finds `python3` and runs the dispatcher with `-I -B`, so nothing in the user's project or environment can be imported and no cache is written into the plugin folder. It always exits 0. On macOS it does not start the `/usr/bin/python3` stub when the Command Line Tools are missing, because the stub opens an install dialog.
- **One warning per session.** The warning is a `systemMessage` in the hook answer. If `python3` is missing or cannot run the program, the launcher has nowhere to note that it warned, so it warns at SessionStart only. If the dispatcher crashes, it writes the error to `local/errors.log` and warns once, remembered in the session's folder under `local/`; if it cannot write that either, it falls back to SessionStart only.
- **Dispatcher**: one program for all hook events. Routing is by event, tool and path, with no model call.
- **Strategies**: one per fact kind, four operations: `admit(candidate)` gives active, pending, ask or refuse; `match(event, facts)` gives the facts relevant to an event; `render(facts, budget)` gives the text to inject; `enforce(event, facts)` gives the facts a tool call breaks, each with the entry that was hit; what follows from a breach (a reminder, then a deny) is the same for every kind and lives in `blocking.py`. The MVP ships `RulesStrategy` for the kinds decision, rule and lesson. Guidelines and ontologies are later strategies and must need no change to the dispatcher or the store.
- **MCP server**: stdio, standard library, started through the launcher (`run.sh mcp-server`, so with the same `python3 -I -B`), `alwaysLoad`. Without `python3` it does not start, and the SessionStart warning has said why. Guidance for Claude sits in its `instructions` string (verified: it reaches Claude even when tools are deferred). It must answer unknown methods with an error; Claude Code sends `server/discover` before `initialize` (verified).
- **Store**: an append-only JSONL event log. Current facts are a fold of the log.
- **Settings**: `userConfig` options in `plugin.json`, asked for when the plugin is installed. Claude Code gives them to hook processes only (`CLAUDE_PLUGIN_OPTION_<KEY>`), not to the MCP server, so the PreToolUse hook passes them on in the note it leaves for each call. One option so far: `why`, see "The gate", point 7.

## Files in the user's project

```
.facts/
  events.jsonl       the log; committed
  FACTS.md           generated: current facts, one line each, grouped by scope; committed
  .gitattributes     events.jsonl merge=union   (verified: merge and rebase keep both sides)
                     FACTS.md merge=union       (it is rebuilt from the log at the next SessionStart)
  .gitignore         local/
  local/             this checkout only: pending.jsonl, declined.jsonl, asked.json, errors.log, and
    session/<id>/    prompts of the session, failure evidence (checks.json), recall state, the turn's nudge
                     state, the count of forms shown, unused passes (passes.json)
```

Session data in `local/session/` is deleted at session end, and at the next session start for every session but the current one (a resumed or compacted session keeps its own). Pending and declined facts stay. A pending remark is kept in `local/pending.jsonl` with its checked fields and is in the log only once the person accepted it; a declined one is kept in `local/declined.jsonl` as hashes of its text and of the quote, nothing readable.

`.facts/` is created by the first write, not before. The first write is usually the typed text of the first prompt, which is local data. So that a project is not marked by a session in which nothing was remembered: while `.facts/` holds only local data its `.gitignore` is `*` and git does not see the folder; the first shared file (the log) rewrites it to `local/` and adds `.gitattributes`; and at session end a `.facts/` with no log and no file under `local/` is removed.

## Events

One JSON object per line. The format is defined in `events.schema.json` (JSON Schema draft-07), which is the source of truth, and every event is validated against it by the vendored `fastjsonschema` 2.21.2 before it is written. (2.22.3 does not run on Python 3.9.)

This merges two proposals from the research: the field set of the SQL sketch in `fact-storage-and-ontologies.md`, which the owner approved, and the event names from `trail-code-lessons.md`.

Every event:

| Field | Meaning |
| :- | :- |
| `v` | format version, `1` |
| `id` | event id, random, never a counter |
| `type` | see below |
| `fact` | id of the fact the event is about, stable across revisions; absent on `lesson.evidence`, which comes before any fact |
| `ts` | UTC time to the second |
| `session` | session id from the hook input |
| `author` | `git config user.name`, else the OS user name; never an email |
| `branch` | current git branch |
| `source` | `user-quote`, `evidence`, `inferred`, or `system` for an event the plugin makes by itself (a sweep, a violation, a followed rename). A `fact.added` is never `system`. |

All of these are set by plugin code, never by Claude.

| `type` | Extra fields | Meaning |
| :- | :- | :- |
| `fact.added` | full fact, see below; optional `supersedes` | a new fact, or the replacement of an old one |
| `fact.confirmed` | `text` if edited, `lifetime` if changed, `reason` if added | a pending fact was accepted in the form; or a reason was added to a fact that had none |
| `fact.retired` | `reason` | ended by a person |
| `fact.expired` | `reason` (the condition that was met) | ended by its lifetime |
| `fact.violated` | `tool`, `matched` | a tool call hit the rule's matcher |
| `fact.promoted` | | the rule now denies: source `system` after the second violation, `user-quote` when the person typed `block <id>` |
| `fact.allowed_once` | | the person typed `allow <id>`; source `user-quote` |
| `fact.stale` | `reason` (what is gone) | an anchor is gone; source `system` |
| `fact.unstale` | `reason`; `anchors` when a person answered the form (the anchors the fact has from now on) | the code is there again (`system`), or the person kept or updated the fact (`user-quote`) |
| `fact.anchor_moved` | `from`, `to` | a rename was followed (`system`), or the person gave the new place in the form (`user-quote`); the fold moves the anchor and every `paths` entry at or under `from` |
| `lesson.evidence` | `check` (what is checked: `test`, `build`, …), `failed`, `passed` (the two commands) | a check failed and later passed; written when a lesson cites it, source `system` |

The fact carried by `fact.added`:

| Field | Meaning |
| :- | :- |
| `kind` | `decision`, `rule` or `lesson` |
| `text` | one sentence, at most 200 characters |
| `quote` | the user's words, verbatim, for `user-quote` facts |
| `reason` | the why |
| `lifetime` | `{type, value?}`, see "Lifetime"; `until-text-gone` may carry `path`, and `until-branch-merged` carries `at` and `new`, set by the plugin |
| `matchers` | `paths`, `commands`, `keywords`, `forbid`, `forbid_commands`; see "Matchers" |
| `always` | true for the always-on list |
| `enforcement` | `remind` or `block` |
| `anchors` | list of `{path, symbol?, hash, commit?}`, set by the plugin; no `commit` outside git; see "Staleness" |
| `evidence` | ids of `lesson.evidence` events, for lessons |
| `tier` | `active` or `pending` |

A fact is current when it has a `fact.added` (and, if pending, a `fact.confirmed`), and no `fact.retired`, no `fact.expired`, and no later `fact.added` that supersedes it. A replacement counts while it holds: a pending one replaces nothing; retiring the replacement brings the old fact back, which is the undo; and a replacement that ends by itself (`fact.expired`) brings the old fact back too. In a chain (A replaced by B, B by C) only the last one is current. Violations are counted from `fact.violated` events, and a fact with two of them counts as promoted also without a `fact.promoted` event (two branches that each saw one breach, merged). The fold does not depend on the order of lines in the file, which a union merge can change.

## `remember`

Claude supplies: `text`, `kind`, `quote`, `reason` (optional), `lifetime`, `matchers`, `always`, `supersedes`, `anchors`, `evidence`. Everything else is set by code.

The tool answers with one of: saved (and the one-line notice to show), look-alikes found (say duplicate, replacement or separate), refused with a hint, or the result of the form.

A PreToolUse hook answers `allow` for the plugin's own tools. Without it every call stops at a permission prompt in default permission mode (verified).

**Which session a call belongs to.** The server is one process for the whole run of Claude Code and is not told the session id, which changes on `/clear`. The same PreToolUse hook therefore leaves a note in the session's folder, named by a hash of the call's arguments, with the session id and whether the call came from a subagent. The server computes the same hash and reads the note (verified: the arguments arrive unchanged). With no note and exactly one live session in the checkout, that session is taken; otherwise the session is unknown and no quote verifies.

Built: `text`, `kind`, `quote`, `reason`, `lifetime`, `matchers` (`paths`, `commands`, `keywords`, `forbid`, `forbid_commands`), `always`, `supersedes`, `evidence` and `anchors` (a list of `{path, symbol?}`; hash and commit are the plugin's). `enforcement` is not a field of `remember`: Claude cannot mark a rule hard. `quote` is required except for a lesson. `review` walks the facts that may be out of date and then the pending list; with `stale: true` only the former. `list` takes optional words to narrow by, or `history: true` for the facts that no longer hold, each with what became of it (replaced by which fact, ended by a person, ended by itself; the last 30); `forget` takes a fact id and writes `fact.retired` with source `inferred`; for a rule that blocks it is refused unless the person typed a word that asks for it in this session (forget, drop, remove, retire, delete, undo, lift).

## The gate: keeping non-facts out

The gate's purpose is that nothing is stored that the user did not say or that did not happen.

1. **What the person typed.** One shared function, used by every hook. From the UserPromptSubmit `prompt` it removes system and hook wrappers and `<pasted_content id="...">` blocks (verified wrapper), and it ignores prompts that begin with a tag such as `<task-notification>` (verified: the hook fires for those) and payloads that carry an `agent_id` (verified field). When unsure, the text was not typed.
2. **Quote check.** Both sides are normalised (Unicode NFC, straight quotes, backticks dropped, collapsed whitespace, case ignored). The quote must be found in the typed text of this session, be at least three words long, and share a content word with the fact text.
3. **Clear or doubtful.** Clear means: the quote verifies, and it contains a directive word (always, never, must, don't, do not, we use, from now on, remember) and shares a content word with the fact. Everything else is doubtful.
4. **Tiers.** A clear fact is active at once, with a one-line notice and an undo. A doubtful fact opens the form. Doubtful means here: the quote verifies but holds no directive word. A quote that does not verify is refused, never asked about. A quote with a temporary word never gives a lasting fact unasked; see "Lifetime" for what it gives. A replacement of a current fact needs no directive word; see "Replacing a fact".
5. **Lessons.** A lesson needs no quote. It is active when it cites strong evidence the hooks recorded in this session; with weak evidence or none, the form. See "Lessons from failures".
6. **Subagents.** Nothing is captured from a subagent. `remember` from a subagent gives a pending fact at best: if the quote verifies against what the person typed in the main conversation it goes to the pending list, with no form.
7. **Stored form.** One sentence (nothing may follow the first full stop; `e.g.` and the like do not count); a reason present or asked for; not a duplicate; has a matcher or is always-on, otherwise refused with a hint. At most 10 always-on facts. If the quote names a folder or file of the project with a slash (`api/`), the fact must carry a `paths` matcher, otherwise it is refused with a hint: without this a folder rule was saved with keywords only and came up everywhere (seen in a live run).

**The reason.** If the quote itself holds a reason (because, so that, in order to, otherwise) and `reason` is empty, the call is refused until Claude passes it. If the person gave none, the setting `why` decides (owner's decision, 2026-12-07): `save`, the default, keeps the rule without asking; `ask` keeps it and tells Claude to ask why once; `form` opens the form, which has a Why field, before the rule is kept. In every mode the form has the Why field, and a reason given later in the same session is added to the fact: `remember` with the same text and a reason writes `fact.confirmed` with `reason`.

## The form

A doubtful fact is confirmed with an MCP elicitation form opened by the server (verified: fields are editable and the answer goes straight to the server). Fields: the fact text, editable, an optional why, and Holds: for good, for this session only, or the end that was proposed. The choices of Holds are plain words (`enum` with no titles), so they read the same whichever way the client draws them. The message shows the person's own words and where the fact would apply.

- Accept: saved with the edited text. The log gets two events: `fact.added` with tier `pending` and the final text, then `fact.confirmed`, so the log shows that a person said yes. An edit that cannot be stored (two sentences, over 200 characters, a secret) leaves the remark pending.
- Decline: not saved, and not offered again.
- Escape: later. The fact goes to the pending list. (The owner's M2 demo showed this works. The server treats every answer that is not a clear accept or decline as later, so it does not depend on what exactly Escape returns.)

At most three unsolicited forms per session; after that doubtful facts go straight to pending, as they do when the client offers no forms. Forms the user asks for do not count: those of `/facts:review`, and those of the `why: form` setting. The yes cannot be moved to another text: the answer carries the text itself and comes straight to the server. A declined remark is refused when it is proposed again as a doubtful one; said again as a clear rule it is saved.

While a form is open the server keeps reading: it answers pings, queues other requests, and closes the form as later when Claude Code cancels the tool call.

`/facts:review` (a skill that tells Claude to call the `review` tool) walks the pending list with the same form, oldest first, after the facts that may be out of date (see "Staleness"). Escape stops the walk. A remark whose path no longer exists, or that is known by now, is dropped with a line saying so. SessionStart tells the person how many remarks wait.

## Capture

- UserPromptSubmit spots decision wording in typed text and adds a nudge to call `remember`: the directive words, softer wording such as "we should", "I prefer", "would be nicer", and the wording of a change ("we moved to", "we switched to", "we no longer"). The nudge says to pass `supersedes` when the remark changes a recorded fact. Text with a temporary word gets its own nudge, which asks for a `lifetime`; it never leads to the Stop reminder, because such a remark is as often a one-off.
- Stop checks once per turn: nudged and no `remember` call (a refused call counts as a call), one reminder (verified: Stop context continues the turn). Only for strong wording (always, never, must, we use, from now on, remember) in a sentence that is not a question: "do not run it" and "do we always squash?" are too often one-offs to be worth an extra turn.
- After a fail-then-pass, PostToolUse adds a nudge to record a lesson, with the evidence id. See "Lessons from failures".

## Recall

Facts reach Claude through hooks only. Injected text is written as statements about the project, not as commands.

| When | What | Limit |
| :- | :- | :- |
| SessionStart, and again with `source: compact` (verified) | always-on facts, one line each | 10 |
| UserPromptSubmit | facts matching the typed text | 2 |
| PreToolUse | facts matching the path or command | 2 |

Each fact once per session; the record resets at every SessionStart except `source: resume` (after a start, a clear or a compaction the earlier text is no longer in front of Claude). A subagent has its own record, so what it was shown is still shown to the main conversation. Deny rules are outside the budget. Ranking: matcher hit +4, title or keyword word +3, body word +1, minimum 3; ties go to hard rules, then to newer facts.

What counts as a hit: on a prompt, a path named in the typed text that falls under a `paths` glob is a matcher hit, each `keywords` entry found is +3, and so is the name of a `commands` entry ("add it with npm"); words the typed text shares with the fact's sentence are +1 each. On a tool call, the file a file tool touches (Read, Edit, Write, MultiEdit, NotebookEdit, Grep, Glob) or a path in a Bash command under a `paths` glob, and a Bash command that starts with a `commands` entry, are matcher hits; `keywords` found in a Bash command are +3. Words of the same stem count as the same word (`install`, `installing`).

Context added on PreToolUse arrives with the tool result, too late to change that call (verified). Only a deny changes the current call.

## Matchers

Written by Claude in `remember`, validated by the plugin: relative, no `..`, a path glob must match a tracked file; at most 10 entries of 300 characters.

- `paths`: globs on the file a tool touches. `api/` and `api` cover the folder; `api/*.ts` and `src/**/*.sql` are globs from the top of the project; a name without a slash (`*.sql`) matches at any depth.
- `commands`: prefix or pattern on a Bash command. `npm` matches every command of a shell line that starts with it (`cd web && npm ci`, `CI=1 npm test`), not `pnpm`; an entry with `*` is a glob over one command.
- `keywords`: words in the typed prompt.
- `forbid_commands`: commands that must not be run, by how they start, matched like `commands`. Each entry is also added to `commands`, so the rule comes up there.
- `forbid`: a text that must not be written into a file, at least three characters. It is looked for, as written and not inside a longer name, in what Write, Edit, MultiEdit and NotebookEdit would write, in files under the rule's `paths` (anywhere in the project when it has none, never in `.facts/`). An edit that only keeps a line that already had the text does not count. A Bash command counts as well (since 2026-12-08; in the owner's dry run of the demo Claude edited with `sed -i` and no rule was ever broken): it breaks the rule when the text stands in a step of the line that can write, and, for a rule with `paths`, the command names a file the rule covers. A step can write when it redirects to a file or runs anything but a program that only looks (`grep`, `cat`, `git`, `sed` without `-i`, …), so `grep 'style=' src/views.tsx` passes and `sed -i`, a script in a heredoc, `echo … >> file` and `… | tee file` count. What the command really does is not known: there is no "it only keeps the text" for a shell command, and a script that merely mentions the text is stopped too. This errs towards stopping, against the usual direction, because the person's `allow` lifts it for a call and a missed breach is the brief's own failure case. A script that builds the text from pieces is not seen.

`paths`, `commands` and `keywords` say where a fact applies and only ever bring it up. Only `forbid` and `forbid_commands` can count a violation or back a deny (owner's decision, 2026-12-07: with "every `commands` hit counts", a rule saved with `commands: [npm, pnpm]` would block pnpm; in the first live run Claude wrote exactly that). Word similarity may remind, never block.

**What may be forbidden.** Every `forbid` and `forbid_commands` entry must stand in the person's quote as words of its own (`npm` does not stand in "pnpm"), otherwise the call is refused with a hint. A lesson forbids nothing (owner, 2026-12-07): it is in Claude's words. A replacement that inherits the old fact's matchers does not inherit what it forbade.

## Blocking

Built in M6. The four points marked "owner" were decided by the owner on 2026-12-07, one question at a time; the rest was put to the owner as one list and accepted.

**A violation** is a tool call that breaks what a current fact forbids (owner), in the main conversation or in a subagent: a forbidden command, or a forbidden text that a file tool or a writing shell command would put into a file the rule covers (see `forbid` under "Matchers"). It is looked for on PreToolUse, where the exit code does not matter.

- First: the call goes through. `fact.violated` is written (`tool`, and `matched`: the entry, never the command or the content), Claude gets a reminder with the result, the person one line.
- Second, in any session and on any checkout that has the log (owner: the count is shared): `fact.violated` and `fact.promoted`, and the call is denied (verified: a deny holds in bypass-permissions mode).
- Later: denied, and nothing is written.

When a call breaks several rules and one of them blocks, the call is denied and nothing is counted for the others, because it did not run.

**The deny reason** says what was stopped, the rule and its id, who added it, when and why, how it came to block (broken before, or set by a person), that the rule's own sentence names the usual way and that no other route should be tried, and how to lift it. There is no field for the alternative: the sentence of a rule carries it ("installed with pnpm, never npm"). The person sees one line with the allow phrase.

**`allow <fact id>`**, typed by the person: one pass. The UserPromptSubmit hook reads it from the typed text, writes `fact.allowed_once` and keeps the pass in the session folder. The next call that breaks that rule goes through, uncounted, and uses the pass up; a call the rule does not cover leaves it. Typed twice it is still one pass. Unused, it is gone with the session.

**`block <fact id>`**, typed by the person (owner): the rule blocks from now on, without waiting for two violations (`fact.promoted`, source `user-quote`). The notice of a saved rule that forbids something names the phrase. Claude cannot mark a rule hard.

Both phrases are found anywhere in the typed text, not after a negation ("do not allow f-…"), never in pasted text or a subagent's prompt. A fact that forbids nothing answers that it can only remind.

A lasting change means ending the rule (`forget`) or replacing it. A promoted rule is not demoted.

## Lifetime

Each fact has one, stored as `{"type": ..., "value": ...}`. `permanent` and `session` have no value; the others need one (the date as `YYYY-MM-DD`, the branch, the path, the text, or the condition in words). `until-text-gone` may also name the `path` to look in.

- `permanent`
- `session`: ended at the next session start
- `until-date`
- `until-branch-merged` or `until-branch-deleted` (local git only)
- `until-path-gone` or `until-text-gone`
- `ask`: a condition the plugin cannot check; it becomes a question at session start

**What a temporary word does** (built in M3; the split of the word list and the tiers are choices made while building):

- A temporary word in the quote (today, for now, until, waiting on, and similar) means the fact is never saved for good unasked.
- A word that only says "not for good" (for now, today, this week, …) and no lifetime, or `permanent`: the fact is `session`.
- A word that opens a condition (until, till, waiting on, waiting for, while we) and no lifetime: refused with a hint that lists the lifetimes. With `permanent` passed explicitly, the form opens with Holds, because such a word also stands in rules that last ("never merge until the checks are green").
- A quote with a temporary word and a lifetime that ends is saved at once, with no form, also without a directive word: the person said how long it holds, and it ends by itself. The notice says so (`Remembered for this session only: …`).
- A lifetime that ends on a quote with no temporary word is accepted as Claude gave it; the tier follows the usual rule.

**When a fact is saved** the condition must be one the plugin can watch from that moment: the date is real and not over, the branch exists (local or remote-tracking), the path exists, the text is found. Otherwise the call is refused with a hint; for a branch the plugin cannot see, the hint points to `ask`.

**The sweep** runs at every SessionStart, before recall. It ends a fact (`fact.expired`, source `system`, the condition as `reason`) only when that is sure, tells the person in one line per fact (`systemMessage`; at most five lines, then a count) and tells Claude that the fact no longer holds. If the sweep fails, the error is logged and the session starts with the facts it has.

- `session`: the fact's session is not this one. Not checked when the start is a resume or a compaction, which are the same conversation.
- `until-date`: the day after the date. The fact holds through its day (local time).
- `until-branch-merged`: the branch's tip is contained in the main line: the branch `origin/HEAD` points to, `main`, `master`, or the branch the fact was saved on. Local git only, so a squash merge is not seen. When the fact is saved the plugin stores the tip as `at`. If the tip was already contained in the main line then (a branch with no commit of its own), it also stores `new`, and the branch counts as merged only once its tip has moved. Otherwise `at` reaching the main line is enough, so a branch that was merged and deleted before the next session is still seen as merged.
- `until-branch-deleted`: no local and no remote-tracking branch of that name.
- `until-path-gone`: the path is not in the working tree.
- `until-text-gone`: the text is not in the file, or `git grep` (untracked files included, `.facts/` left out) does not find it. Outside git the project's files are read, up to 5000; above that the fact holds.
- `ask`, a branch condition outside git, and a branch that is gone without having been seen merged: a question. At a fresh start or a clear, Claude is told to put it to the person in its next reply and to call `forget` if the fact has ended. Each fact is asked about once per day (`local/asked.json`).

**Said again.** When a `session` fact is proposed and a session-only fact with the same text or quote ended in an earlier session, the form opens with Holds set to "for good". Accept keeps what Holds says; decline and Escape keep it for this session. This form counts towards the three per session; without a form it is saved for the session.

`/facts:review` drops a waiting remark whose end has come: a `session` one from an earlier session, or one whose condition can no longer be watched.

## Staleness

Built in M7. The three points marked "owner" were decided by the owner on 2026-12-07, one question at a time; the rest are choices made while building.

Only declared anchors are judged, never names in the fact's text.

**Anchors** (owner). Every plain entry of a fact's `paths` (a folder or a file that exists, never a glob) is an anchor, made by the plugin. Claude may add more in `remember`, as `{path, symbol?}`: the path must exist and be relative, a symbol needs a file and must stand in it. The plugin stores with each the content hash of the file (a folder's is never compared) and, in git, the commit at that moment. At most 10. A pending remark keeps its anchors.

**What is looked at.** A path is gone when nothing is there, or when it is a folder with no file in it. A symbol is gone when the file no longer holds it as a whole word (for `Type.method` only `method` is looked for); a file over 2 MB is not judged.

- **Unambiguous git rename**: the path is gone and `git diff --name-status -M <the anchor's commit>` against the working tree (so a staged `git mv` counts before it is committed) shows one place it went: for a file, its rename; for a folder, every renamed file under it went the same way. `fact.anchor_moved` is written, the fold moves the anchor and the fact's `paths` entries at or under the old path, and the person and Claude get one line (`… now points at server/api (api was renamed).`). The fact's sentence is not changed. A symbol must still stand in the file at its new place.
- **Gone, with no rename to follow** (a plain `mv` git does not know, a deleted file, a folder split two ways, no git), or the symbol gone: `fact.stale` with what is gone, once. The fact is still brought up, with `may be out of date: …` on its line, also in `FACTS.md`.
- **There again** (another branch, a restored file): `fact.unstale`, by itself.
- **Content changed**: nothing is written. When the fact is shown to Claude its line carries `` `path` changed since this was recorded ``. Only for a file anchor without a symbol; never in `FACTS.md`.

**When.** In the sweep at every SessionStart, after the lifetime sweep, and before a fact is shown at a prompt or a tool call (only the facts about to be shown; a rename followed there adds its line to the injected text). A failure is logged and the facts are shown as they are.

**The form** (owner: Claude opens it). At a fresh start the person sees one line per flagged fact, and Claude is told to call `review` with `stale: true` in its next reply, once per day and fact (`local/asked.json`, shared with the lifetime questions); the person's line comes at every fresh start. `/facts:review` walks the flagged facts first. `review` looks at the anchors again before it asks, so a fact whose code came back is not asked about. Without a form the flagged facts are listed.

The form shows what is gone, the fact, who added it and when, and has three fields: the text, `Now at` (optional), and `What now`: update it, retire it, keep it as it is (the default). What the answers do (owner):

- **Retire**: `fact.retired`, source `user-quote`. This also ends a rule that blocks: the answer is the person's own.
- **Keep**: `fact.unstale` with the anchors that still hold; the dead ones are dropped, so the fact is never flagged for them again.
- **Update**: an edited text is written as `fact.confirmed` with `text`; a new place as `fact.anchor_moved` from the first dead anchor to it (which moves the `paths` entry too), then `fact.unstale` with the new anchors. An edited text or a filled `Now at` counts as an update whatever the choice says, unless it says retire. A place that is not in the project, or an edit that cannot be stored, changes nothing.
- **Decline or Escape**: the fact stays flagged; Escape stops the walk.

## Replacing a fact

Built in M4. The four points marked "owner" were decided by the owner on 2026-12-07; the rest are choices made while building.

**Look-alikes.** Before a new fact is saved, `remember` compares it with the current facts. A fact looks like the new one when:

- both are about the same command (the first word of a `commands` entry), or share a `keywords` word: whatever their sentences say ("We use bun." against a rule on `npm`);
- their `paths` overlap, or either of them is always-on (which overlaps every scope), and their sentences share a content word;
- with no shared scope, their sentences share two content words.

Words are compared by stem, a little more loosely than in recall (`managed`, `management`). The check errs towards hits: a wrong hit costs Claude one more call, a miss leaves two lines that may contradict each other.

**Hold and ask Claude** (owner). With a look-alike and no `supersedes`, nothing is saved. The answer lists up to three look-alikes, closest first, with their ids, and Claude calls again with `supersedes`: the id of the fact the new one replaces, or `"none"` when it is a separate fact that holds beside them. For a duplicate it does not call again. A fact with the same sentence as a current one is dropped as before.

**`supersedes`** takes the id of a current fact; anything else is refused. The new fact carries the id, and the fold takes the old one out of the current list. With no matchers and no `always` given, the replacement applies where the old fact did.

**Automatic with the person's words** (owner). A replacement whose quote verifies is saved at once, also without a directive word ("we moved to bun"): it changes something that already was a fact. The notice names both (`Replaced: "old" is now "new" … To undo: "forget f-…"`). Everything else follows the usual rules: a quote that does not verify is refused, a subagent's replacement waits in the pending list, and a remark that opens the form for another reason (a condition word with `permanent`, the `why: form` setting) shows `Replaces: "old"` in it and replaces only on Accept. A pending fact never replaces an active one; if the old fact ended while the remark waited, it is saved as a fact of its own.

**The undo** (owner). `forget` on the replacement brings the old fact back, and the answer says so (`"old" holds again (f-…)`).

**A replacement that ends** (owner). "Use bun for now" over "we use pnpm" replaces the pnpm rule while it holds, so the two are never shown together. When it ends by itself the old fact holds again; the line at session start says so. The sweep looks again at a fact that came back, since its own end may have come in the meantime.

**History.** `FACTS.md` and recall show current facts only. A replacement's line carries `replaced f-…`, which points at the history; `list` with `history: true` shows the old fact and what replaced it. Old versions stay in the log.

## Lessons from failures

Built in M5. The split into strong and weak evidence is the owner's decision of 2026-12-07; the rest are choices made while building.

**What is watched.** PostToolUse and PostToolUseFailure, for Bash and the edit tools only (a `matcher` in `hooks.json`), in the main conversation only. Per session the plugin keeps, in `local/session/<id>/checks.json`, a count of these calls, when the last edit was, the open failures and the evidence found. It keeps commands, cut to 300 characters, and never output; a command that holds a secret is not kept.

**A check** is a shell command that says what it does: a task word among its first words (`test`, `build`, `lint`, `typecheck`, `format`, `check`, `install`, `migrate`, `start`, `deploy`, or a tool that stands for one, such as `pytest` or `tsc`), or a program with subcommands (`docker compose up`). The task is the check's name, so `npm test` and `make test` are the same check. Look-only commands (`ls`, `cat`, `grep`, `git`, …), plain programs (`mkdir`, `python3 script.py`), interrupted and background runs do not count. Claude Code does not fire PostToolUseFailure for a permission denial.

**A hidden exit code.** Claude often runs `npm test 2>&1 | tail` or `make test; echo $?`, which exit 0 whatever the check did (seen in the first live run: nothing was recorded). For a line with a pipe, `||` or a command after the check, the hook reads the output as it arrives: marks of failure (`npm error`, `FAILED`, `2 failed`, `Traceback`, `make: ***`, `exit: 1`, …) make it a failure; otherwise it is a pass, a sure one only with a mark of passing (`passed`, `ok`, `exit: 0`, …). Empty output says nothing.

**Both in one line.** Claude often runs the command and its replacement in one call (`npm run build 2>&1 | tail -5; echo "---"; npm run build:css 2>&1 | tail -3`; seen in the owner's dry run of the demo on 2026-12-08, where it gave no lesson and booked the failure for the wrong command). Such a line is a fail-then-pass by itself when two of its commands are the same check and not the same command, the output has a mark of failure, and a mark of passing comes after the last of them: the first of the two is booked as failed, the last as passed. Only the order of the output says so, so the evidence is always weak and the person is asked. A line with a mark of failure that is no such pair is booked as a failure of its first check (before: its last), so that the other command can still pass in a later call.

**Fail-then-pass.** A failure stays open for 20 watched calls. When the same check passes:

- a file was edited in between: weak evidence (most often an ordinary bug fix);
- no edit, and the command is another one (`npm test`, then `make test`) or a watched command passed in between (`npm install`): strong evidence;
- no edit, the same program with other arguments: weak; the very same command again: nothing (a flake);
- a pass that is not sure is never strong.

**The nudge.** One per pair of commands, three per session, none when a current lesson already covers the passing command. It names both commands and the evidence id (`v-…`), and says what happens: saved at once, or the person is asked.

**The lesson.** `remember` with `kind: lesson`, no quote, and `evidence`. The ids must be ones of this session; a made-up id is refused. The sentence must name the program that passed. The plugin adds the matchers itself: the two commands as `commands`, the task as a `keywords` entry, so that "run the tests" brings the lesson up at the prompt, before any command runs (context added on PreToolUse comes too late for that call). Strong evidence: `fact.added` with source `evidence` and the notice `Learned: …`. Weak evidence: the form, which says that Claude proposes it and what was seen. No evidence: the form, source `inferred`. From a subagent: the pending list. The `lesson.evidence` event is written to the log when a lesson cites it, once, before the fact; red-green cycles nobody cites leave nothing in the shared log. The `why` setting does not apply to such a lesson.

A lesson the person states themselves ("tests run with make here, never npm") is an ordinary fact with a quote.

## Secrets

The check lives in the one function that writes any file. It looks for exact values from the `.env*` files at the top of the project and from the environment, known key shapes, and long random strings; hashes, ids and paths are exempt. From the environment only variables with a secret-sounding name count (key, token, secret, password and the like; a variable whose name ends in `SESSION_ID` or `SESSION_IDS` is an id, not a secret), and from env files also values that look random: ordinary settings such as a port or `production` must not make every fact that mentions them unsaveable. On a hit the write is refused and Claude is told to restate the fact without the value. A prompt that fails the check is kept as a hash only, so quotes from it cannot verify. Never log the environment or full tool output.

Our own patterns, written from scratch. No code or tables are copied from Trail; the README credits it.

## User commands

`/facts:list` (a skill that tells Claude to call the `list` tool once and show the result as it is; a word after it becomes `about`, `history` becomes `history: true`; added in M8 on the owner's word, because the ids for `allow` and `block` had no official place to be read), `/facts:review`, and plain language through the MCP tools ("forget the pnpm rule", "what do you know about tests?"). The readable list is `.facts/FACTS.md`.

## Signals from Claude Code (verified)

- `CLAUDE_PROJECT_DIR`, `CLAUDE_PLUGIN_ROOT` and `CLAUDE_CODE_SESSION_ID` are in the hook environment.
- `CLAUDE_CODE_SESSION_ATTENDED` is `1` with a person present and `0` under `claude -p`.
- `CLAUDE_CODE_MESSAGING_TOKEN` is in the hook environment and is a credential.
- PostToolUseFailure carries `error` with the exit code and stderr.
- MCP tool names are `mcp__plugin_<plugin>_<server>__<tool>`.

A working example of the hook wiring, the outputs and a standard-library MCP server with an elicitation form is in [`prototypes/probe/`](../prototypes/probe/).
