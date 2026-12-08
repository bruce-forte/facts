# Roadmap

Design decisions and their reasons: [research/ideas-vs-requirements.md](./research/ideas-vs-requirements.md).

## MVP

Plan written 2026-12-06. Built: M0 to M8. Scope: the six acceptance rows and the no-secrets rule from [INSTRUCTIONS.md](./INSTRUCTIONS.md), one fact type handled by `RulesStrategy`. Platforms: Linux and macOS, interactive sessions, Python 3.9 or newer.

### How the work is cut

Nine milestones, M0 to M8. Each one ends with something a person can see in a real session, so the plugin is usable after every milestone and the order can stop early if time runs out. Milestones 1 to 7 each close one or two acceptance rows.

A milestone is done when:

1. its unit tests pass on the system Python and on Python 3.9 (`make test`, `make test39`);
2. its demo, run by hand through `./try-plugin` on another project, behaves as written;
3. `./check` shows no new FAIL;
4. its demo is written into [PLAYBOOK.md](./PLAYBOOK.md) as steps a person can follow.

### Layout

In this repo:

```
solution/
  .claude-plugin/plugin.json     name: facts
  hooks/hooks.json               every event goes to one launcher
  .mcp.json                      the stdio server, alwaysLoad
  run.sh                         launcher: finds python3, fails open with one warning
  vendor/fastjsonschema/         pinned 2.21.2, with its licence
  skills/review/SKILL.md         /facts:review
  skills/list/SKILL.md           /facts:list
  facts/
    dispatcher.py                hook event -> strategies -> inject or deny
    server.py                    MCP server: remember, list, forget, review, form
    pending.py                   the pending and declined lists, the count of forms
    settings.py                  the plugin's userConfig options
    store.py                     the one function that writes; fold of the log
    schema/events.schema.json    the event format (draft-07), source of truth
    typed.py                     what the person typed (no wrappers, no pastes)
    gate.py                      quote check, tier, duplicates
    secrets.py                   refuse-on-write check
    lifetime.py                  the temporary-word list, lifetime checks, the sweep at session start
    lessons.py                   which check failed and what later passed; the nudge; evidence
    blocking.py                  what breaks a rule; reminder, then deny; allow and block
    anchors.py                   path, symbol, rename follow
    recall.py                    matching, ranking, budget, once per session
    render.py                    FACTS.md and injected text
    strategies/base.py           admit, match, render, enforce
    strategies/rules.py          RulesStrategy
tests/                           stdlib unittest; not shipped
Makefile                         development tasks: test, test39, check, try, try-nopython, vendor
README.md                        the hand-in README
```

In the user's project, and nowhere else:

```
.facts/
  events.jsonl       append-only log, committed
  FACTS.md           generated list for people, committed
  .gitattributes     events.jsonl merge=union
  .gitignore         ignores local/
  local/             this checkout only: session logs, pending facts, error log
```

### Rules that hold in every milestone

- One write function. Every file the plugin writes goes through `store.py`, which runs the secret check and the schema check first. No other module opens a file for writing.
- Hooks never stop work because of our own fault. Any crash exits 0 and shows one warning per session.
- Nothing is logged wholesale: no environment dump, no full tool output. Session logs keep what the quote check and the lesson evidence need, and are deleted at session end and at the next start.
- No network calls.
- Author, time, branch, source, tier and status are set by code. Claude supplies only the fields of `remember`.
- Test fixtures contain nothing key-shaped, because `./check` scans every file.

### Milestones

**M0. Skeleton and safety rails.** Built 2026-12-06; the owner ran the demo the same day and it passed. No acceptance row yet; everything later stands on it.

- Rename the plugin to `facts` in `plugin.json` and `marketplace.json`; set the marketplace owner.
- `run.sh` launcher and a dispatcher that receives every hook event and does nothing.
- `store.py`: append an event, validate it against the schema with the vendored validator, fold the log into current facts, write `FACTS.md`, create `.facts/.gitattributes` and `.facts/.gitignore` on first write.
- `secrets.py`, called from the write function: `.env` values, environment values, known key shapes, long random strings; exemptions for hashes, ids and paths.
- `Makefile`, tests, a first root `README.md` so `./check` stops failing on it.
- Demo: `make try P=<project>`: the session starts and the plugin loads with no warning. `make try-nopython P=<project>` hides `python3` from the PATH: one warning appears and work continues.

**M1. Remember and bring back.** Built 2026-12-06; the owner ran the demo on 2026-12-07 and it passed, with two notes in [REVIEW_NOTES.md](./REVIEW_NOTES.md). Rows: "Remember what was agreed, and why", "Apply a rule only where it belongs".

- MCP server with `remember`, `list`, `forget`; guidance in the `instructions` string; a PreToolUse hook that approves the plugin's own tools.
- `typed.py`: strip system and hook wrappers, drop `<pasted_content>` blocks, ignore prompts that start with a tag such as `<task-notification>`, ignore subagent payloads.
- UserPromptSubmit stores the typed text of each prompt in `local/`. `gate.py` verifies the quote against it and sets the tier; in this milestone a doubtful fact is refused with a hint.
- Recall: always-on facts at SessionStart (also after compaction), matching facts on UserPromptSubmit and on PreToolUse, with the agreed budget, ranking and once-per-session rule. Matchers: `paths`, `commands`, `keywords`.
- Demo: in session A say "we use pnpm, never npm" and "in `api/` handlers return Result, never throw, because the client retries on 500". Start session B: asked to install a package, Claude uses pnpm and can say who decided it, when and why. Editing a file in `api/` brings up the second rule; editing elsewhere does not.

**M2. Keeping non-facts out.** Built 2026-12-07; the owner ran the demo the same day and it passed, with no review notes. Strengthens row 1; delivers the gate.

- Capture nudge on decision wording in typed text; one reminder from the Stop hook when a nudged turn ended with no `remember` call.
- The elicitation form for doubtful facts: Accept, Decline, Escape as decided; cap of three per session; declined facts remembered so they are not offered again.
- Pending list in `local/`; `/facts:review` walks pending facts with the same form.
- Mechanical checks on the stored form: a reason is present or asked for, the text is one sentence, no duplicate.
- Added on the owner's word (2026-12-07): the plugin setting `why` (`save`, `ask`, `form`) for a rule that comes with no reason; default `save`.
- Demo: state a clear rule in passing without asking to save it; it is saved with a one-line notice. Say something vague; the form appears. Press Escape; the fact shows up in `/facts:review`. Ask Claude to remember something you never said; it is refused.

**M3. Rules that end.** Built 2026-12-07; the owner ran the demo the same day and it passed. Row: "Know when a rule stops applying", first half.

- `lifetime` on each fact: permanent, session-only, until a date, until a branch is merged or deleted, until a path or a text is gone.
- The temporary-word list forces a lifetime other than permanent; a marker with no stated end gives a session-only fact.
- Sweep at SessionStart ends facts whose condition is met and says so in one line. A condition the plugin cannot check becomes a question at session start.
- Demo: "use port 3001 for now" is gone in the next session. "Leave `pricing/` alone until the `redesign` branch is merged" holds, then ends by itself in the first session after the merge.

**M4. Replace, do not contradict.** Built 2026-12-07; the owner ran the demo the same day and it passed. Row: "Keep the instructions clean".

- `remember` returns look-alikes and saves nothing until Claude says which it is; `supersedes` by id, or `none` for a separate fact; automatic with a verified quote, directive word or not; exact duplicates dropped.
- Forgetting a replacement, or a replacement that ends by itself, brings the old fact back.
- `list` with `history` shows what was replaced or ended.
- `FACTS.md` shows only current facts, one line each, grouped by scope; history stays in the log.
- Demo: after "we use pnpm", say "we moved to bun". One rule remains, the old one is in the history with what replaced it, and `FACTS.md` has no duplicate or contradiction.

**M5. Lessons from failures.** Built 2026-12-07; the owner ran the demo the same day and it passed. Row: "Learn from what went wrong".

- PostToolUseFailure and PostToolUse record, per session, which check failed and what later passed: by command name, inside a bounded window, ignoring permission denials and look-only commands.
- After a fail-then-pass, the hook nudges Claude to record a lesson citing the evidence. With strong evidence (it passed with no file edited in between) the lesson is active at once; with weak evidence (after edits) or none, the form. Owner's decision, 2026-12-07.
- Lessons are recalled on a matching command before it is run again.
- Demo: in a project where `npm test` fails and `make test` works, let Claude find that out. In the next session it runs `make test` first.

**M6. From reminder to block.** Built 2026-12-07; the owner ran the demo the same day and it passed. Row: "Stop a rule being broken again".

- `forbid` and `forbid_commands` matchers checked on PreToolUse; each entry must stand in the person's quote. `commands` alone never counts (owner's decision, 2026-12-07). First hit: allowed, reminder, `fact.violated`. Second hit: the rule is promoted and the call denied.
- Deny message: what was stopped, the rule, who added it, when and why, the usual way (the rule's own sentence), how to lift it.
- One-time pass when the person types `allow <fact id>`; recorded as an event. The person makes a rule hard from the start by typing `block <fact id>`. Lessons never block.
- Demo: with the pnpm rule, make Claude run `npm install` twice. The second is blocked with the full message. Type the allow phrase; one call passes and the block returns.

**M7. Noticing that the code moved.** Built 2026-12-07; the owner ran the demo and reported on 2026-12-08 that step 7.6 works. Row: "Know when a rule stops applying", second half.

- Anchors on facts: path and optional symbol, validated when the fact is saved. Every plain `paths` entry is an anchor by itself (owner's decision, 2026-12-07); Claude may add more.
- Sweep at SessionStart and a check before a fact is shown: an unambiguous git rename updates the anchor with a notice; path or symbol gone flags the fact stale, recalls it with a warning and opens the form (update, retire, keep): Claude is told at session start to call `review`, once a day (owner's decision); changed content adds a soft note only.
- Demo: move the `api/` folder with `git mv`; the rule follows. Delete a file a rule is anchored to; the next session flags it and asks.

**M8. Hand-in.** Built 2026-12-08. The owner ran the demo script three times that day and reported after the third that everything works; the first two runs found two faults in the plugin, both fixed (a lesson when both commands ran in one shell line; forbidden text written by a shell command). macOS was not checked, no machine here could, and the README says so. The full run of the playbook was replaced by the demo script (below).

- `README.md`: what the plugin does, how to install it, every file it writes and where, "no network calls", the Python requirement, the vendored package and its licence, credit to Trail.
- Run the demos of M0 to M7 in order on one real project through `./try-plugin`, from an empty `.facts/`.
- Check on macOS with the Command Line Tools Python if a machine is available; if not, the README says it was tested on Linux only.
- On the owner's word (2026-12-08) the full run above is replaced by one demo script, [DEMO.md](./DEMO.md): three minutes on a TodoMVC clone, starting with the install from the marketplace.
- `./check` with no FAIL; work log committed.
- Added on the owner's word (2026-12-08): `/facts:list`, a command for the list of facts, from their review notes.

### If time runs short

Cut from the end, in this order: the soft "content changed" note and rename following in M7 (keep "path gone"); the allow phrase in M6 (retire the rule instead); the Stop reminder in M2. M0 to M4 and the block in M6 are the core and stay.

### Choices made in this plan that were not asked

- Pending facts and the list of declined facts live in `.facts/local/`, which is gitignored, so unconfirmed remarks are not shared with the team.
- Tests use the standard library's `unittest`, so development needs no extra packages beyond `uv` for the Python 3.9 run.
- The MCP server offers `remember`, `list`, `forget` and `review`. Confirming, editing and retiring happen through the form.

### Known risks

- Escape on the elicitation form: the owner's M2 demo showed it keeps the remark for later. The raw answer was not looked at; the code treats anything but accept and decline as later.
- Hooks were never run under Python 3.9 inside Claude Code; `make test39` covers the code, not the launch.
- A rule without a mechanical matcher can be reminded but not counted or blocked. The README must say so.
- No deadline is recorded here. The order above assumes the earliest rows matter most if time is short.

## After the MVP

Items deferred during the design interviews on 2026-12-05 and 2026-12-06:

- **Expiry through `gh`.** Local git ancestry cannot see a squash merge. `gh pr view` can, but it is a network call that the README must explain. Until then, such conditions become a session-start question.
- **Haiku gate judge.** A second-opinion model that sorts durable facts from one-off remarks, plugged in behind the gate interface (a mod's `$.model.complete` is the candidate route).
- **`GuidelinesStrategy`.** Long guideline files with Do / Don't examples, injected as pointers.
- **`OntologyStrategy`.** Deterministic domain checks. Research ruled out OWL; ast-grep rules or generated tests are the candidates.
- **Hand-run command.** A small `facts` command for a terminal outside Claude Code, if `/facts:review` proves awkward.

From the spec's own extension list:

- Turn a command that keeps failing into an instruction, not only what the person types.
- Retire instructions that never matter.
- Replay a corrected moment with and without an instruction, and keep it only if the outcome changes.
- Back an instruction with a check, such as a test or a lint rule, where one fits.
