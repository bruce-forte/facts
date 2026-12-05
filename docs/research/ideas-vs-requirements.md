# Will the ideas in IDEAS.md solve the problems in INSTRUCTIONS.md?

Written 2026-12-05. This is the synthesis of three research files and one design interview:

- [claude-code-plugin-capabilities.md](./claude-code-plugin-capabilities.md): what a plugin and its hooks can do.
- [fact-storage-and-ontologies.md](./fact-storage-and-ontologies.md): storage, staleness, expiry, ontologies, secrets, retrieval.
- [prior-art-and-bgfinder.md](./prior-art-and-bgfinder.md): the zircon hooks, Trail, and comparable systems.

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

## Not yet decided

- Recall budget: how many facts per injection and how they are ranked.
- Exact event schema and the fields of the `remember` tool.
- Which matcher fields a rule may carry, and who writes them (assumed: Claude, when calling `remember`).
