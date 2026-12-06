# Will the ideas in IDEAS.md solve the problems in INSTRUCTIONS.md?

Written 2026-12-05. This is the synthesis of three research files and one design interview:

- [claude-code-plugin-capabilities.md](./claude-code-plugin-capabilities.md): what a plugin and its hooks can do.
- [fact-storage-and-ontologies.md](./fact-storage-and-ontologies.md): storage, staleness, expiry, ontologies, secrets, retrieval.
- [prior-art-and-bgfinder.md](./prior-art-and-bgfinder.md): the zircon hooks, Trail, and comparable systems.
- [trail-code-lessons.md](./trail-code-lessons.md): a source-level study of Trail-Code, added 2026-12-06. Its outcome is in "Changes after the Trail-Code study" below.

Evidence for each claim is in those files. Items marked UNVERIFIED there are still unverified; nothing here was tested in a running session.

## Short answer

The core of IDEAS.md holds: an accumulate-only fact history, glob-based pairing of facts with code, a hook dispatcher with strategies, separate write and read paths, and markdown as a projection. Four parts do not survive as written: SQLite as the store, ontologies/OWL, a decision model on the read path, and a confirmation dialog on every save. Three things the spec requires are absent from IDEAS.md: learning from failures, the no-secrets rule, and escalation from reminder to block.

## Verdict per idea

| Idea in IDEAS.md | Verdict | Why |
| :- | :- | :- |
| Datomic-style history (identity + changes over time) | Works, simplified | Keep the append-only log, supersession as a new event, and provenance on the event. Full entity-attribute-value datoms are more than ~100 facts need. |
| SQLite as the embedded store | Dropped | No runtime with SQLite is guaranteed, native modules cannot build at install, a binary file cannot be reviewed or merged in git. A JSONL event log gives the same semantics. |
| `paths` globs pairing facts with code | Works | Proven by the zircon `guidelines.mjs` hook. Needs additions: command matching, prompt-time recall, rule text injection, a deny path. |
| "bgfinder has the enforcing hooks" | Wrong project | bgfinder has only the guideline files. The hook lives in zircon (`.claude/hooks/guidelines.mjs`), and its sibling `docs.mjs` already detects doc/code drift. |
| Hook dispatcher with strategies | Works | Hooks to one dispatcher command to a local store is fully supported. `additionalContext` on PreToolUse is confirmed; deny-with-reason holds in every permission mode. |
| Decision model (Haiku) | Not needed for the MVP | Prompt hooks cannot reach the store and can only allow or block. The session's own Claude has more context. A Haiku judge is possible later through a mod's `$.model.complete`. |
| stdio MCP server with `remember` | Works | Supported in a plugin's `.mcp.json`. Research called it heavy for one tool; the owner chose to keep it. Tools are deferred behind tool search unless flagged `alwaysLoad`. |
| Dialog (yes / no / talk) before every save | Works, narrowed | Possible in interactive sessions. Asking on every remark repeats the user; dialogs are kept for doubtful cases. |
| Rules / Guidelines / Ontologies as separate kinds | Works as a seam | One strategy interface, one store. Only Rules ships in the MVP. |
| OWL ontologies for deterministic validation | Won't work | Reasoners need a JVM or pip. Nothing maps a code edit to ontology assertions deterministically. OWL would infer that two addresses are the same individual instead of flagging a violation. Deny matchers on tool input do the deterministic part now. |
| Markdown projections | Works | Generated markdown in the store folder for people to read. Native `.claude/rules` projection was considered and declined (see decisions). |
| CQRS (write path differs from read path) | Works | Write: MCP tool plus gate. Read: hooks folding the log. |

## Coverage of the acceptance criteria

| Spec row | Covered by IDEAS.md? | What closes it |
| :- | :- | :- |
| Remember what was agreed, and why | Partly: no who / why fields | Event carries author, time, reason and the user's verbatim quote. |
| Know when a rule stops applying | Partly: no condition evaluator | `lifetime` on each fact, checked locally; code anchors swept at session start. |
| Apply a rule only where it belongs | Yes | Glob, command and keyword matching in hooks. |
| Learn from what went wrong | No | Hooks log failures and later fixes; a lesson citing that evidence is admitted. |
| Keep the instructions clean | Yes | Supersede events instead of contradicting lines; duplicate check on write. |
| Stop a rule being broken again | Partly: no violation counter | Violation events on the fact; second one promotes it to deny. |
| Never keep a secret | No | Refuse-on-write check, applied to facts and to per-session logs. |

## Decisions from the design interview (2026-12-05)

Answers given by the project owner. The recommended option was accepted unless noted.

1. **Sessions are interactive only.** First answered "unknown, design for both"; later corrected by the owner: the plugin is never run headless. Dialogs may be relied on.
2. **MVP scope:** the six rows plus the secrets rule, with one fact type (`kind`: decision, rule, lesson). The design must leave room for guidelines and ontologies through the strategy pattern (owner's addition).
3. **Purpose of the gate:** keep non-facts out of the store (owner's statement).
4. **Two tiers.** A clear, explicit statement by the user goes active at once with a one-line notice and undo. A doubtful candidate triggers a dialog: yes / no / edit / later. "Later" puts it in a pending list in the store folder, where it is not recalled until confirmed through a skill (owner's pending-list idea).
5. **Gate judge:** the session's Claude proposes a fact through the `remember` tool with a verbatim quote of the user's words; plugin code verifies the quote appears in a real prompt, runs the secret and duplicate checks, and sets the tier. No second model call. A Haiku judge goes on the roadmap behind the same gate interface.
6. **Temporary facts** (owner's addition): each fact carries a `lifetime` in its metadata and the plugin ends the fact itself. A temporary marker with no stated end ("for now", "today") gives a session-only fact: active for the session, ended at the next session start, kept in history, offered for promotion if the user repeats it.
7. **Location:** inside the project, committable, in a dot folder. Derived caches and session-only data are gitignored.
8. **Store:** append-only JSONL event log as the source of truth, current state folded from it, readable markdown generated. Changes go through the tool, not hand edits.
9. **Runtime:** Python 3, standard library only, written for 3.9 so the macOS Command Line Tools Python works; a thin `sh` launcher that fails open with a clear message. `make` may be used for development tasks (owner's addition). The zircon hook logic is ported from `.mjs`.
10. **Recall:** hooks only. The plugin writes only inside its own folder and never touches `CLAUDE.md` or `.claude/`.
11. **Write path:** stdio MCP server (owner's choice over the recommended CLI plus skill).
12. **Escalation:** each detected violation is an event; the second promotes the rule to deny on matching tool calls. The deny message shows the rule, who / when / why, and how to override. A rule can be marked hard from the start.
13. **Lessons:** active when they cite a failure and a fix the plugin's hooks recorded; otherwise a confirm dialog.
14. **Staleness:** an unambiguous git rename updates the anchor with a notice. A vanished anchor or heavily changed content flags the fact as stale, recalls it with a warning, and a dialog offers update / retire / keep.
15. **Expiry conditions:** local only, no network: date reached, branch merged or deleted, path or text absent. Conditions that cannot be checked become a session-start question. `gh` for squash merges goes on the roadmap (owner's addition).
16. **Secrets:** refuse the write and say why; Claude restates the fact without the value. Session logs hold hashes or short excerpts and are deleted at the next session start.
17. **Author:** `git config user.name`, falling back to the OS user name. No email is stored.
18. **Strategy seam:** one strategy per fact kind with four operations, `admit`, `match`, `render`, `enforce`; the dispatcher, event log, gate, secret check and lifecycle are shared. MVP ships `RulesStrategy`.
19. **Supersession:** automatic when the new fact carries the user's verified quote (notice plus undo); a dialog when the replacement is Claude's inference. Exact duplicates are dropped. Old versions stay in history.
20. **Names:** plugin `facts`, store folder `.facts/`. `plugin.json` and `marketplace.json` need the rename.

## Open risks to test before building on them

- Whether the permission prompt for an MCP tool shows the fact text legibly, and which dialog mechanism (AskUserQuestion by instruction, MCP elicitation, `requiresUserInteraction`) behaves best. Decision 11 makes this the first spike.
- Default tool availability on current macOS (Perl, `jq`, `sqlite3`, Python stub) rests partly on memory, not on a current source; only the Python 3 stub and Command Line Tools Python 3.9 were confirmed. Python 3.9 compatibility must be tested, since this machine runs 3.14.
- Quote verification depends on capturing `prompt` in UserPromptSubmit; the transcript schema is undocumented and must not be relied on.
- Hooks fail open on crash or timeout, so a broken dispatcher silently disables blocking. `onFailure: "block"` exists from v2.1.295.
- Detecting a violation is only mechanical for rules with a matcher (glob, command pattern, forbidden text). Rules without one can be reminded but not counted or blocked.
- Hook-injected context is lost on compaction; re-inject on `SessionStart` with matcher `compact` (PostCompact has no output channel).
- `./check` fails today: no root `README.md`. Its secret scan covers every pushable file, so test fixtures must not contain key-shaped strings.

## Changes after the Trail-Code study (2026-12-06)

Trail-Code saves "learnings" per repository and has paid for several of our design questions with real bugs. The owner decided the following after reading the summary. Where a line names a decision number, it amends that decision above.

**Choices**

- **Decision 8, store.** Keep the single JSONL event log. Two branches that both append would conflict in git, so the plugin writes `.facts/.gitattributes` with `merge=union` for the log. Event ids are random, order comes from the timestamp.
- **Decision 14, staleness.** A fact is flagged stale, with a dialog, only when it is sure: the path is gone after rename-follow fails, or the anchored symbol no longer appears. Changed content under an anchor adds a soft note on recall and no dialog. Names that appear only in a fact's text are never judged.
- **Recall budget (was undecided).** Up to 10 always-on one-line facts at session start and again after compaction; 2 facts per prompt; 2 per tool call, injected before the edit; each fact once per session. Deny rules are outside the budget. Ranking: matcher hit +4, title or keyword word +3, body word +1, minimum 3; ties go to hard rules, then to newer facts.
- **Dialog cap.** At most 3 unsolicited dialogs per session; further doubtful facts go straight to the pending list. A declined fact is never offered again. Dialogs the user triggers do not count.
- **Use of Trail's work.** Reimplement from the described behaviour in our own Python, with our own secret patterns; no copied tables. The README credits Trail as inspiration.

**Refinements accepted as a set**

- **Quote check (decision 5).** Normalise both sides before matching. Strip system and hook wrappers and pasted blocks from the captured prompt; a quote found only in pasted text is not the user's words. The quote must be a few words long and share a content word with the fact. A dialog "yes" is bound to a hash of the exact text shown. One shared function decides what the person typed; when unsure, it was not typed.
- **"Clear statement" (decision 4).** Mechanical test: the verified quote contains a directive word (always, never, must, don't, we use, from now on) and shares a content word with the fact. Anything else is doubtful.
- **Subagents (decision 1).** Nothing is captured from a subagent's prompts; `remember` called by a subagent yields a pending fact at best.
- **Temporary facts (decision 6).** A status-word list (today, for now, until, waiting on, and similar) forces a `lifetime` other than permanent.
- **Provenance (decision 17).** Author, time, branch and `source` (user quote, evidence, inferred) are set by plugin code, never by Claude.
- **Blocking (decision 12).** Only rules with a mechanical matcher can be counted or denied. Word similarity may remind, never block. Trail's word-based block gave four false conflicts on one pull request and was switched off.
- **Lesson evidence (decision 13).** The same check, identified by command name, failed and then passed, with an edit or a command change in between, inside a bounded window. Permission denials and look-only commands are ignored.
- **Supersession (decision 19).** By id only. A pending or inferred fact never replaces an active one without confirmation.
- **Secrets (decision 16).** The check lives in the single function that writes any file: facts, pending list, session logs. It adds an exact match against `.env` values. A prompt that fails the check is kept as a hash only. Session logs are deleted at session end as well as at the next start. (Trail's own save path skips its secret check; that is the mistake to avoid.)
- **MCP (decision 11).** Guidance for `remember` goes in the server's `instructions` string, which survives tool deferral. The server is launched from the plugin folder.
- **Matchers (was undecided).** Claude writes `paths`, `commands`, `keywords` and `forbid` when calling `remember`; the plugin validates them (relative, no `..`, a glob must match a tracked file). A fact with no matcher that is not always-on is refused with a hint. At most 10 always-on facts.
- **Schema (was undecided).** Event names and `remember` fields as proposed at the end of [trail-code-lessons.md](./trail-code-lessons.md); to be fixed when the store is built.

**Must not copy from Trail:** default-on telemetry, `git fetch` at session start, `npx -y` in `.mcp.json`, the update check, cloud sync.

## Loose ends closed (2026-12-06, second interview)

- **Event schema.** The proposed schema is accepted. It is written as JSON Schema (draft-07) in one file, the single source of truth, and checked at runtime in the write function by a vendored copy of `fastjsonschema`. The pinned version is 2.21.2: 2.22.3 does not run on Python 3.9.
- **Vendoring rule** (owner's idea). Third-party packages may be committed into the plugin when they are pure Python. Packages with compiled code cannot be vendored, because a binary is tied to one Python version, system and processor; the standard `jsonschema` package fails this test. The licence text of each vendored package ships with it and the README says so.
- **Violation.** A violation is a tool call that hits a rule's matcher. The first goes through, with a reminder and a `fact.violated` event. The second, in any session, promotes the rule; it and later matching calls are denied.
- **Lifting a block.** The deny reason tells Claude to ask the user. The user types a phrase such as `allow <fact id>`; the UserPromptSubmit hook, not Claude, sees the typed text and grants one pass for the next matching call, recorded as an event. A lasting change means retiring or editing the rule.
- **Capture trigger.** The UserPromptSubmit hook spots directive or decision wording in typed text and adds a nudge to call `remember`. The Stop hook checks once per turn and reminds once if a nudged turn ended with no call. Standing guidance sits in the MCP `instructions` string.
- **Failure mode.** Hooks fail open, loudly: the launcher prints one visible warning per session when `python3` is missing or the dispatcher crashes, and errors go to a gitignored log in `.facts/`. The README names Python 3.9 or newer as the one requirement.
- **User commands.** One skill, `/facts:review`, for pending, stale and recently saved facts; everything else in plain language through the MCP tools; a readable list in `.facts/FACTS.md`. Whether the review flow works well inside Claude Code is to be checked. The fallback is a small hand-run command; note that a plugin's `bin/` is on the PATH only for Claude's Bash tool, so by hand it needs a full path or an alias.
- **Platforms.** Linux and macOS. Windows is out of scope.
- **Prototypes.** Throwaway plugins live in `prototypes/`, outside `solution/`. Results: [prototype-results.md](./prototype-results.md).

**From the first prototype run.** A PreToolUse hook must allow the plugin's own MCP tools, or every `remember` call stops at a permission prompt. UserPromptSubmit also fires for task notifications, so the typed-text filter is required.

## Dialog mechanism (decided 2026-12-06, after the interactive checks)

A doubtful fact is confirmed with an MCP elicitation form opened by the `remember` tool: editable fact text and a lifetime choice. Accept saves the text as edited; Decline means no, and the fact is not offered again; Escape means later, and the fact goes to the pending list. The answer reaches the plugin's server directly, which is the proof that the user answered. The server enforces the cap of three per session. `/facts:review` walks pending and stale facts with the same form.

Also settled by the checks: a hook approves the plugin's own tools (needed in default permission mode); pasted text is recognised by its `<pasted_content>` wrapper and excluded from quote checks; `CLAUDE_CODE_SESSION_ATTENDED` tells whether a person is present; SessionStart with `source: compact` re-injects the always-on facts.

## Not yet decided

Nothing. The remaining unverified points are listed in [prototype-results.md](./prototype-results.md).
