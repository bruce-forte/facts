# Prior art for the project-memory plugin, and what the "bgfinder" hooks really are

Researched 2026-12-05. Local sources are cited as `path:line`; web sources were fetched on that date. Claims marked UNVERIFIED could not be confirmed on a primary page; claims marked "inference" come from reading code without running it.

## Bottom line

- **bgfinder has no guideline hook.** Its own index says so: "There is no hook enforcing them yet" (`/home/addamsson/projects/bgfinder/docs/guidelines/readme.md:7`). The hook the owner remembers is `.claude/hooks/guidelines.mjs`, byte-identical in `zircon`, `wowtrader` and `get-swell-in-forever`. Section A.1 describes that one.
- **The guidelines hook is a good scoping core and nothing more.** It is 217 lines of dependency-free Node that matches path globs and command prefixes, and announces each guideline once per session. It never blocks, has no write path, no expiry and no prompt-level recall.
- **Its sibling `docs.mjs` is the more valuable find.** It already does a form of staleness enforcement: a Stop hook that blocks until docs whose `covers:` globs match changed files have been re-read.
- **Trail, already installed on this machine, solves about half the acceptance criteria.** It has who/when/why learning files, `replaces` supersession, staleness from vanished `touches:`, a refuse-on-secret gate, transcript signals for "failed then fixed" and "user corrected", and a gate against the agent marking a rule mandatory on its own. Copy its mechanisms, not its size.
- **Nothing surveyed does three things the spec asks for:** condition-based expiry, staleness of a rule against the code as a first-class check (Trail and `docs.mjs` come closest), and escalation from reminder to block after repeated violations. Those are where the entry can be new.
- **IDEAS.md covers scoping and the store well, and misses three rows.** It has no failure-learning path, no violation counter for escalation, and no secret filter. It also names no mechanism for evaluating an expiry condition.
- **IDEAS.md is over-built in three places.** OWL ontologies, a separate MCP server and a SQLite event store are each replaceable by something smaller that judges can read: one markdown file per fact, with `supersedes`, `valid_until` and `touches` in frontmatter.
- **Claude Code's own memory leaves a clear gap.** `.claude/rules` with `paths:` scopes by file only, ignores every other frontmatter field, and has no provenance, expiry or enforcement. Auto memory is off in the judging harness (`try-plugin`, last lines: `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`).

---

## A. Local prior art

### A.1 The guidelines hook (zircon, not bgfinder)

**Where it is**

| Thing | Location |
| --- | --- |
| Hook script | `/home/addamsson/projects/zircon/.claude/hooks/guidelines.mjs` (same md5 in `wowtrader`, `get-swell-in-forever`) |
| Wiring | `/home/addamsson/projects/zircon/.claude/settings.json:3-11` (SessionStart, matcher `compact`) and `:29-37` (PreToolUse) |
| Companion skill | `/home/addamsson/projects/zircon/.claude/skills/guidelines/SKILL.md` |
| Guideline files | `/home/addamsson/projects/zircon/docs/guidelines/*.md` (65 to 353 lines each) |
| bgfinder | guideline files only, in `/home/addamsson/projects/bgfinder/docs/guidelines/`; its `.claude/settings.json` wires only Trail's SessionStart hook |

**How it works, end to end**

1. **Trigger.** PreToolUse with matcher `Edit|Write|MultiEdit|NotebookEdit|Bash` runs `node "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/guidelines.mjs"` (`settings.json:31-36`).
2. **Target.** For file tools it takes `file_path` or `notebook_path`, makes it repo-relative, and ignores anything outside the project (`guidelines.mjs:64-70`). For Bash it splits the command line on `&&`, `||`, `;`, `|`, newlines and brackets, then strips env assignments and wrappers such as `sudo`, `rtk`, `env` (`:85-90`).
3. **Load.** It reads every `.md` in `GUIDELINES_DIR` (default `docs/guidelines`) except `readme.md`, on every call, and keeps those with `paths` or `commands` (`:92-108`).
4. **Frontmatter.** A hand-written parser handles `key: a, b` lines and YAML block lists, splitting on commas outside `{}` so `*.{kt,kts}` survives (`:117-155`).
5. **Path match.** Globs become regexes: `*`, `**`, `?`, `{a,b}`; a glob with no `/` matches the file name at any depth; a leading `!` excludes (`:157-195`).
6. **Command match.** A guideline matches when a command segment equals a `commands` entry or starts with it plus a space (`:75`). Example: `commands: "git commit, git rebase, ..."` in `docs/guidelines/git.md`.
7. **Dedupe.** Announced file paths are kept in `os.tmpdir()/claude-guidelines/<session_id>.json` and filtered out next time (`:31`, `:42-50`).
8. **Reset.** On SessionStart with source `compact` the state file is deleted, "since the reminder may have been summarized away" (`:15-16`, `:33-36`).
9. **Output.** It emits `hookSpecificOutput.additionalContext` listing the matching files and titles, and tells Claude to read them and to use the `guidelines` skill (`:52-61`). It injects pointers, not content.
10. **Failure mode.** Everything is wrapped in a `try` that swallows errors: "A broken guideline or unexpected input must never block the agent" (`:213-217`).

`keywords` and `related` are never read by the hook. The skill says so: "check `keywords` yourself, since the hook can't" (`SKILL.md`, step 2). `type` is a human note about shareability.

**Weaknesses**

- **Advisory only.** There is no deny path, so it cannot satisfy "block the action".
- **Once per session.** A rule announced at tool call 3 is not repeated at call 300 unless a compaction happens.
- **Pointers cost a round trip.** Claude must choose to open a 350-line file. That suits long guidelines and is wrong for a one-line rule.
- **Bash edits are invisible to path matching.** `sed -i` on a `.kt` file triggers nothing. `docs.mjs` solves this with mtime snapshots (below).
- **No prompt or read events.** Nothing fires on UserPromptSubmit or Read, so "task" and "moment" scoping do not exist.
- **Read-modify-write state.** Parallel tool calls can lose an entry in the JSON state file. `docs.mjs` uses an append-only log for exactly this reason (`docs.mjs:14-15`).
- **Timeout value.** `"timeout": 5000` (`settings.json:10`, `:36`) is probably meant as milliseconds; the sibling hooks use `30`. Hook timeouts are in seconds (hooks reference; units not re-checked for this report).
- **No lifecycle.** No author, date, reason, expiry or supersession.

**Lift as-is**

- The glob compiler and `matchesPaths` (`:157-195`).
- `commandSegments` (`:85-90`).
- The frontmatter parser (`:117-155`).
- Per-session dedupe with reset on compaction.
- The fail-open wrapper.

**Must change for a plugin**

| Now | In a plugin |
| --- | --- |
| Wired in project `.claude/settings.json` with `${CLAUDE_PROJECT_DIR}` | `hooks/hooks.json` or inline `hooks` in `plugin.json`, with `${CLAUDE_PLUGIN_ROOT}` (pattern in A.3) |
| Reads `docs/guidelines` | Reads the plugin's own fact store in the target project |
| Injects file names | Injects the rule text itself when it is short, with who/when/why |
| State in `os.tmpdir()` JSON | Append-only log per session; cross-session counters in the project store |
| Never blocks | Returns `permissionDecision: "deny"` with `permissionDecisionReason` for escalated rules |
| PreToolUse only | Also UserPromptSubmit, PostToolUseFailure, SessionStart (all sources), Stop |

### A.2 `docs.mjs`: staleness enforcement that already works

`/home/addamsson/projects/zircon/.claude/hooks/docs.mjs` with `/home/addamsson/projects/zircon/scripts/docs-check.mjs`.

- **Link from doc to code.** A doc declares `covers: "<globs>"` in frontmatter, using the same glob syntax as `paths` (`docs-check.mjs:4-7`).
- **Change tracking.** PostToolUse records edited files. For Bash it snapshots mtimes of all git files in PreToolUse and diffs them in PostToolUse (`docs.mjs:45-47`, `:56-62`, `:125-142`).
- **Read tracking.** A Read counts only if it was the full file (`:118-123`). Compaction appends `forget-reads` (`:43`).
- **Enforcement.** On Stop it emits `{"decision":"block","reason":...}` listing docs that cover changed files and were not re-read since, files no doc covers, and broken links (`:73-116`).
- **Escape hatch for the person only.** `DOCS_CHECK=off` or a one-use `build/docs-check-skip` file, and the block reason tells Claude never to create it (`:74-79`, `:114`).

**Worth taking:** the `covers` idea is "this fact is about these files". The same link gives both scoping (inject when touched) and staleness (re-verify when changed). The mtime snapshot is the cheap way to see Bash-made changes.

**Weakness:** it does not check `stop_hook_active`; it relies on the list emptying. It also forces a full re-read where a targeted question would do.

### A.3 Trail (`@trailhq/trail-code`, formerly graft)

Installed at `/home/addamsson/.local/share/mise/installs/node/26.13.0/lib/node_modules/@trailhq/trail-code/` (below: `$T`). The repo's `graft/` folder is its local code-map cache; `.agentfiles/` is an unrelated skill-sync manifest. Neither holds memory.

**How it hooks in.** A small committed shim, `.trail/hook.cjs`, is called with an event name and imports the real code from the installed package (`/home/addamsson/projects/bgfinder/.trail/hook.cjs:119-124`). The user-level wiring in `~/.claude/settings.json` covers PreToolUse (edit and Bash), PostToolUse, PostToolUseFailure (Bash), UserPromptSubmit, Stop, SessionStart and SessionEnd. Every command ends in `|| exit 0` so a broken hook never blocks.

**Storage.** One markdown file per learning in `.trail/learnings/`, committed with the change. Real example, `/home/addamsson/projects/bgfinder/.trail/learnings/2026-11-16-reddit-dropped-as-an-image-source-bruce.md`:

```markdown
---
title: "Reddit dropped as an image source: anonymous access is blocked"
author: Bruce
date: 2026-11-16
standing: true
id: l-f9122f71
scope: repo
status: active
src: init-sessions
---
## Tried and ruled out
- Reddit's public JSON API now returns 403 without a registered OAuth app. ...
```

The README adds `touches:` (files, or `path#Symbol`) and the body sections `## Decided`, `## Tried and ruled out`, `## Watch out` (`$T/README.md`, "A learning is a file").

**Patterns worth imitating**

| Need | Trail's mechanism | Source |
| --- | --- | --- |
| Supersede without editing | `trail note --replaces <id>`; the old file is never edited and only the newest is read. `status` may be `held`, `replaced`, `retired`. | `$T/dist/notes/replace.js:1-5`; `.trail/hook.cjs:168-202` |
| Staleness | A learning "may be stale" when a `touches:` path no longer exists, or `path#Symbol` no longer contains the symbol as a whole word. Names in the body are deliberately not checked: that flagged 10 of 38 learnings and nearly all were false. | `$T/dist/notes/stale.js:1-21`, `:72-98` |
| Quality gate on save | Refuses a learning that names no code, gives no reason, reads as status ("PR is open", "today"), or duplicates another by Jaccard word overlap. Warns over 250 words. | `$T/dist/notes/note-gate.js:1-14` |
| Secrets | "A text with one is refused, not scrubbed: a scrubbed command no longer works, and a missed shape in a shared file is the worst case." Provider-key prefixes, `NAME=value`, bearer tokens, private keys, URL passwords, long random strings; hashes, UUIDs and placeholders exempt. | `$T/dist/notes/secrets.js:1-25` |
| When to ask for a save | Transcript signals, best first: `fixed` (test failed, then passed after an edit), `corrected` ("no, ...", "we use ..."), `undone`, `chose`, `overrode`, `shipped`, `explored`. At most 3 asks per session. A tool-call count was tried and dropped because it fired on setup. | `$T/dist/claude/note-signals.js:1-31` |
| How it asks | Stop hook returns `{"decision":"block","reason":...}`; never twice in a row, guarded by `stop_hook_active`. | `$T/dist/claude/stop.js:125-146`; `$T/dist/claude/hook-io.js:123` |
| Who may make a rule mandatory | `--always-follow` is honoured only if the person ran it at a terminal, or a line they typed contains "always/never/must/even if..." and shares a word with the title. | `$T/dist/notes/always-follow-gate.js:1-15`, `:23`, `:66-74` |
| Block once, then let through | Before `git commit/push`, `trail check` runs with a 3.5 s budget. A conflict warns; with `SHIP_CHECK_STOPS` it denies once and lets the identical retry pass. It is off because word matching gave 4 false conflicts on one PR. | `$T/dist/claude/pre-bash-check.js:1-26`, `:112` |
| Prompt-time recall | Learnings are matched by words in the prompt first; the slower graph lookup gets what is left of a 4 s budget. | `$T/dist/claude/prompt-hook.js:1-30` |
| Double registration | If hooks are wired in both the repo and `~/.claude`, the repo copy stands down so context is not injected twice. | `$T/dist/claude/hook-layers.js:1-22` |
| Degrade without the tool | With the package missing, the shim lists up to 12 live learnings at SessionStart from plain files. | `.trail/hook.cjs:126-163` |

**Confirmation model.** Trail does not show a dialog. The agent is told to save; the README says it saves when the person asks, while the Stop hook nudges on signals. Consent is checked in code only for `--always-follow`. Review happens later, in the pull request.

**Weaknesses relative to our spec.** No condition-based expiry. Blocking exists but is switched off. Scoping is by touched file and prompt words, not folder globs. It is very large (the hook module alone is 32 KB) and sends telemetry.

### A.4 Caveman, superpowers, learning-output-style

These show the plumbing only.

- **Inline hooks in the manifest.** Caveman declares hooks inside `plugin.json`, with `${CLAUDE_PLUGIN_ROOT}` and a `statusMessage` (`/home/addamsson/.claude/plugins/cache/caveman/caveman/84cc3c14fa1e/.claude-plugin/plugin.json`):
  ```json
  "UserPromptSubmit": [{ "hooks": [{ "type": "command",
    "command": "node \"${CLAUDE_PLUGIN_ROOT}/hooks/caveman-mode-tracker.js\"", "timeout": 5 }] }]
  ```
- **Separate `hooks/hooks.json`.** Superpowers registers SessionStart with matcher `startup|resume|clear|compact` (`.../superpowers/4.3.1/hooks/hooks.json`), so its context returns after compaction.
- **Per-turn reinforcement.** Caveman re-emits a one-line reminder on every prompt because "models lose it when other plugins inject competing style instructions every turn" (`.../hooks/caveman-mode-tracker.js:70-92`). This is a working precedent for short, repeated injection.
- **Never inject untrusted bytes.** Caveman reads its flag file symlink-safe, size-capped and whitelist-checked, so a planted symlink to `~/.ssh/id_rsa` cannot reach the model (`.../hooks/caveman-config.js:109-140`). Relevant to the secrets rule.
- **Capture by regex on the prompt.** The same hook detects natural-language activation with two regexes (`caveman-mode-tracker.js:23-31`). It is the cheapest form of "decision model".

No other memory-like plugin is installed. `claude-mem` and `hookify` are not on this machine.

---

## B. External prior art

### B.3 Claude Code's own memory

Source for this section unless noted: <https://code.claude.com/docs/en/memory>.

- **CLAUDE.md.** Files at and above the working directory load at launch and are concatenated. Files in subdirectories load "once Claude reads, writes, or edits another file in that subdirectory". `@path` imports go four hops deep and "don't reduce context".
- **`.claude/rules/*.md`.** A rule with `paths:` "loads when Claude uses the Read, Write, or Edit tool on a matching file". It does not load at session start. "`paths` is the only field Claude Code reads from a rule; any other field is ignored without an error."
- **Auto memory.** Stored in `~/.claude/projects/<project>/memory/`, machine-local, written by Claude. "The first 200 lines or 25KB of `MEMORY.md`" load at start. Entries carry a `type` and a `modified` timestamp. Files "stay until you or Claude edits or deletes them".
- **`/memory`.** Lists and opens the files and toggles auto memory. The `#` shortcut is not mentioned on the memory or interactive-mode pages; whether it was removed is UNVERIFIED.
- **Delivery.** "CLAUDE.md content is delivered as a user message after the system prompt ... there's no guarantee of strict compliance".
- **Compaction.** Project-root CLAUDE.md survives. Path-scoped rules, nested CLAUDE.md and "context that hooks added earlier" are summarized away (<https://code.claude.com/docs/en/context-window>).
- **Audit.** `/doctor prompt-audit` finds dead references and contradictions, on demand only.

**The gap the plugin fills**

| Spec need | Built-in |
| --- | --- |
| Who, when, why | None. Only auto memory's `modified` timestamp. |
| Expiry | None, by date or by condition. |
| Staleness when code moves | Manual audit only. |
| Scope by task, prompt or command | File path only, and only on Read/Write/Edit. Skills are the documented route for task relevance. |
| Enforcement | None: "To block an action ... use a PreToolUse hook". |
| Contradictions | "Claude may pick one arbitrarily". |
| Capture | Auto memory, which the judging harness disables. |

**Useful consequence.** The harness reads project settings and the project's `CLAUDE.md` (`try-plugin` comments on `--setting-sources project,local`). Anything the plugin projects into the project's `CLAUDE.md` or `.claude/rules/*.md` is loaded natively next session, with no hook involved. That is a free second recall path.

**Hook facts the design depends on** (<https://code.claude.com/docs/en/hooks>)

- `additionalContext` is accepted on SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PostToolUseFailure and Stop, among others. This settles the open question in `architecture-research.session.md`.
- It is delivered as a system reminder "at the point where the hook fired"; for tool events, next to the tool result.
- Over 10,000 characters it is written to a file with a 2,000-character preview.
- "Write the text as factual statements rather than imperative system instructions"; command-like phrasing "can trigger Claude's prompt-injection defenses".
- PreToolUse `permissionDecision` is `allow`, `deny`, `ask` or `defer`. For `deny`, `permissionDecisionReason` is shown to Claude; for `ask`, to the person.
- Hook types: `command`, `http`, `mcp_tool`, `prompt`, `agent`. Prompt hooks default to the Haiku alias; SessionStart allows only `command` and `mcp_tool`.
- SessionStart `source` is `startup`, `resume`, `clear`, `compact` or `fork`.
- `InstructionsLoaded` exists and reports which instruction file loaded and why. It has no output.
- MCP elicitation shows a terminal dialog, but in `claude -p` runs the task is cancelled (<https://code.claude.com/docs/en/mcp>). Whether plugin-bundled servers behave the same is UNVERIFIED.

### B.4 Comparable systems

| System | Capture | Scoping | Expiry / supersession | Staleness vs code | Enforcement |
| --- | --- | --- | --- | --- | --- |
| Claude Code rules + auto memory | Claude writes auto memory; person writes rules | `paths:` on Read/Write/Edit | None | Manual `/doctor prompt-audit` | None |
| Cursor rules | Hand-written `.mdc` | `alwaysApply`, `globs`, `description` (model decides), manual | None | None | Advisory |
| Cline memory bank and rules | Agent rewrites six markdown files on "update memory bank", no confirmation | Bank: read all, always. Rules: `paths:` over files in context | None | None | Advisory; SDK `beforeTool` can skip a call |
| Windsurf memories and rules | Auto-generated during chat, or on request | Workspace; rules by `trigger:` `always_on`, `glob`, `model_decision`, `manual` | None | None | Advisory |
| Aider conventions | Hand-written `CONVENTIONS.md` | All or nothing (`--read`) | None | None | None |
| claude-mem | Automatic: every tool call compressed by a background worker | Recency index at start, then search | None | None | Never blocks |
| Letta / MemGPT | Agent edits its own blocks | Core blocks always visible; archival by search | None | None | `read_only` protects the memory, not actions |
| mem0 | LLM extracts facts | `user_id`, `agent_id`, `run_id` | `expiration_date` (calendar date) | None | None |
| Zep / Graphiti | LLM extracts entities and edges from episodes | Hybrid search | `valid_at` / `invalid_at` / `expired_at`; contradicted facts invalidated, never deleted | None (fact vs fact only) | None |
| A-MEM | LLM writes notes with keywords and tags | Embedding top-k | Notes rewritten in place, no history | None | None |
| hookify | `/hookify` scans the last 20 to 30 messages for corrections; confirms with AskUserQuestion | `event` + regex conditions | `enabled: false` by hand | None | Static `warn` or `block` per rule |
| claude-reflect | Regex on prompts queues candidates; `/reflect` reviews with Apply / Edit / Skip | Writes to CLAUDE.md at the right level | `--dedupe` | None | None |
| Trail (local, A.3) | Agent saves on request or on Stop-hook signal | `touches:` files, prompt words | `replaces`, `status` | `touches:` path or symbol gone | Deny-once, switched off |
| zircon hooks (local, A.1, A.2) | Hand-written | `paths`, `commands` | None | `covers:` + Stop block | Stop block |

Sources: Cursor <https://docs.grok.com/build/agents-window/rules> (the cursor.com rules URL now redirects there); Cline <https://docs.cline.bot/features/memory-bank>, <https://docs.cline.bot/features/cline-rules>, <https://docs.cline.bot/sdk/plugins>; Windsurf <https://docs.devin.ai/desktop/cascade/memories>; Aider <https://aider.chat/docs/usage/conventions.html>; claude-mem <https://docs.claude-mem.ai/hooks-architecture>; Letta <https://docs.letta.com/guides/agents/memory-blocks>, <https://docs.letta.com/guides/agents/archival-memory>; mem0 <https://arxiv.org/html/2504.19413v1> and <https://raw.githubusercontent.com/mem0ai/mem0/main/docs/core-concepts/memory-operations/add.mdx>; Graphiti <https://arxiv.org/html/2501.13956> and <https://raw.githubusercontent.com/getzep/graphiti/main/graphiti_core/edges.py>; A-MEM <https://arxiv.org/html/2502.12110>; hookify <https://github.com/anthropics/claude-plugins-official/tree/main/plugins/hookify>; claude-reflect <https://raw.githubusercontent.com/BayramAnnakov/claude-reflect/main/README.md>.

UNVERIFIED: Cursor "Memories" (not on the fetched page); Windsurf's on-disk memory path; whether Windsurf asks before saving a memory.

**Lessons worth stealing**

**Cursor.** The four activation modes are the right vocabulary for a `scope` field: always, by glob, by description, manual. Cursor also states a size rule, "Keep rules under 500 lines", and still has no lifecycle, which is the opening for this plugin.

**Cline.** Path rules activate when a pattern matches "any file in your context", which includes the prompt and open tabs, not only the edited file. Its UI shows "Conditional rules applied: ...", and malformed frontmatter fails open. Both are worth copying: tell the person which rules fired, and never break on a bad file. The memory bank itself is the anti-pattern: read everything, every task.

**Windsurf.** `model_decision` as an explicit trigger type keeps the cheap paths (always, glob) free of model calls and reserves judgement for rules that declare they need it.

**Aider.** Nothing to take beyond confirmation that a plain read-only file is the baseline everyone starts from.

**claude-mem.** Progressive disclosure: a small index at SessionStart, details on demand. Also `<private>` stripping at the hook layer before storage. Its automatic capture of every tool call is the opposite of what the spec wants: no confirmation, no reasons, and a standing secrets risk.

**Letta.** Blocks carry a character `limit` and a `description` of what belongs in them. A hard budget per projected file is the simplest way to "keep the files short". Its "dreaming" pass, a background review that consolidates memory after compaction, is the shape of a clean-up job.

**mem0.** The paper's write step is the right one for "replace, don't contradict": retrieve similar memories, then choose ADD, UPDATE, DELETE or NOOP. The shipped SDK is now ADD-only, so do not cite it as working practice. `expiration_date` hides an expired memory instead of erasing it, and a history table keeps old and new values.

**Zep / Graphiti.** This is the Datomic idea already built. Each fact edge carries `valid_at` and `invalid_at` (when it was true in the world) and `created_at` and `expired_at` (when the system learned and retired it). On contradiction it "invalidates the affected edges by setting their tinvalid to the tvalid of the invalidating edge"; the README: "old facts are invalidated — not deleted". Every fact points back to the `episodes` that produced it. Four timestamps plus a source pointer give who/when/why and supersession in one record. The graph and embeddings are not needed at project scale.

**A-MEM.** LLM-generated keywords and tags per note are a cheap retrieval index for prompt-time matching. Rewriting old notes in place loses history, so do not copy that part.

**hookify.** The closest official precedent for "rule as markdown with frontmatter, evaluated in PreToolUse". Rules live in `.claude/hookify.*.local.md` with `name`, `enabled`, `event`, `action: warn|block` and `conditions[]` of `{field, operator, pattern}`; the body is the message; files are re-read on every call. Three things to avoid, all inferences from the source: `warn` emits only `systemMessage`, which the hooks docs define as shown to the user, so Claude may never see it; `deny` omits `permissionDecisionReason`; prompt rules read `user_prompt` where the documented field is `prompt`. It also spawns `python3` on every tool call.

**claude-reflect.** The two-stage capture is the best fit for "a decision made in passing": a regex hook on UserPromptSubmit queues candidates at no cost, and a later pass validates them and asks Apply / Edit / Skip. It also re-checks the queue at PreCompact, before the evidence is summarized away.

### B.5 What makes injected instructions followed

- **Less is followed better.** "Target under 200 lines per CLAUDE.md file. Longer files consume more context and reduce adherence." (<https://code.claude.com/docs/en/memory>)
- **Every line has a cost.** "Every line in it takes a little of Claude's attention on every task, whether it's relevant or not." (<https://code.claude.com/docs/en/best-practices>)
- **Context rot is real.** "As the number of tokens in the context window increases, the model's ability to accurately recall information from that context decreases." Aim for the "smallest possible set of high-signal tokens". (<https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>)
- **Just-in-time beats upfront.** The same article recommends keeping "lightweight identifiers" and loading data at runtime, and describes CLAUDE.md as "naively dropped into context up front".
- **Emphasis does not fix a lost line.** "Adding IMPORTANT probably won't fix it. Either the file has grown long enough that the line gets lost, or the line is a rule that can't have exceptions, in which case it belongs in a hook." (best-practices)
- **Escalation is the documented advice.** "If you keep adding emphasis to a `CLAUDE.md` line and Claude still misses it, that's a sign the line belongs in a hook. The reverse holds too: if you have hooks for things that are only preferences, delete them." (best-practices) This is the sixth acceptance row, stated by Anthropic.
- **Position.** Hook context lands next to the tool result, the most recent position. For long inputs, "queries at the end can improve response quality by up to 30 percent in tests" (<https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices>).
- **Tone.** Newer models "might now overtrigger" on aggressive wording; write facts, not shouted orders. The hooks reference says the same about `additionalContext`.
- **Hook context does not survive compaction.** Re-inject on SessionStart with source `compact`.
- **Outside evidence (not Anthropic).** IFScale reports that "even the best frontier models only achieve 68% accuracy at the max density of 500 instructions", with a "bias towards earlier instructions" (<https://arxiv.org/abs/2507.11538>, abstract only; the task is keyword inclusion, not coding rules).

Not found on any fetched page: a numeric cap on instruction count from Anthropic, and the "may or may not be relevant" wrapper text.

---

## C. Synthesis against the acceptance criteria

"IDEAS" below means `docs/IDEAS.md` plus the design in `architecture-research.session.md`.

| Job | Best prior-art mechanism | IDEAS coverage |
| --- | --- | --- |
| Remember what was agreed, and why | Trail's learning file (author, date, Decided / Ruled out) + Graphiti's source pointer + claude-reflect's queue-then-confirm | **Partial** |
| Know when a rule stops applying | Graphiti `invalid_at` for ending; Trail `touches:` and zircon `covers:` for staleness | **Partial** |
| Apply a rule only where it belongs | zircon `paths` + `commands`; Cline "any file in context"; Trail prompt-word match | **Covered for folders, partial for task and moment** |
| Learn from what went wrong | Trail's `fixed` signal and PostToolUseFailure context | **Missed** |
| Keep the instructions clean | mem0 paper's ADD/UPDATE/DELETE/NOOP + Trail's `replaces` and duplicate gate + Letta's size limit | **Covered in principle** |
| Stop a rule being broken again | hookify's `warn`/`block` + Anthropic's "belongs in a hook" advice; nobody escalates automatically | **Partial** |
| Never keep a secret | Trail's refuse-not-scrub gate; claude-mem `<private>`; caveman's safe read | **Missed** |

### Remember what was agreed, and why

- **What IDEAS has.** An MCP `remember` tool and a confirmation dialog with yes / no / talk about it. The event store gives "when" for free.
- **Gap: who and why are not fields.** The proposed schema is `kind, text, scope, severity, source`. Add `said_by`, `said_at`, `reason`, and a pointer to the session and message, as Graphiti does with episodes.
- **Gap: passive capture.** A decision "made in passing" is by definition one nobody asked to remember. A `remember` tool depends on the model noticing. The backup in the design chat, a judge that spots "always/never/remember", is the main path, not the backup. Use claude-reflect's shape: regex on UserPromptSubmit queues, a later step confirms.
- **Risk: the dialog.** MCP elicitation is cancelled in `claude -p`. If any judging run is headless, a dialog-only write path saves nothing. AskUserQuestion (hookify's choice) or a queue reviewed in the next interactive turn degrades better.
- **Gate the reason.** Trail refuses a learning with no reason. Do the same, or "why" will be empty.

### Know when a rule stops applying

- **What IDEAS has.** Lineage over time, and the `file.x` to `file.y` example.
- **Gap: no way to evaluate a condition.** "Until the redesign is merged" needs a check. Three cheap forms cover most cases: a date, a path that must exist or vanish, a branch merged into main. Anything else becomes a question put to the person at SessionStart ("still true?"). No surveyed system does this; mem0 has dates only.
- **Gap: no staleness detector.** Record `touches` per fact, then check existence at SessionStart as Trail does. Follow Trail's finding and check paths and declared symbols only, not names in prose. `git log --follow` or `git diff -M` gives rename targets, which turns "stale" into "moved to Y, update?".
- **End, do not delete.** Set `invalid_at`; keep the record. This is where the event-sourcing idea pays off.

### Apply a rule only where it belongs

- **What IDEAS has.** Path globs, lifted from the guidelines hook. This works today.
- **Add `commands`.** The real hook has it and IDEAS omits it. "Use `make dev` to start the server", the IDEAS example, is a command-scoped rule, not a path-scoped one.
- **Task and moment.** `keywords` exist in the frontmatter and no code reads them. Match them against the prompt on UserPromptSubmit, as Trail does with words, before reaching for a model.
- **Dedupe needs a refresh.** Once per session is too rare for a long session. Re-announce after compaction (already done) and after N tool calls or on a violation.
- **"Leave it out everywhere else" is testable.** Keep always-on content near zero, or this row fails by construction.

### Learn from what went wrong

- **IDEAS misses this row.** Every write path starts from something the person said.
- **Mechanism.** PostToolUseFailure records the failing command. A later success of a different command for the same goal is Trail's `fixed` signal. At Stop, propose one fact: "X fails here because Y; use Z".
- **Scope it by command.** The resulting fact is recalled on PreToolUse when the same command prefix appears, which is the `commands` trigger again.
- **Keep it bounded.** Trail caps asks at 3 per session and dropped tool-count triggers. Copy both decisions.

### Keep the instructions clean

- **What IDEAS has.** Projections: files are rendered from the store, so duplicates and contradictions are a write-time problem, not a file-editing problem. This is the strongest part of the design.
- **Still needed: contradiction detection on write.** Find similar live facts (FTS or word overlap is enough at this scale), then choose add, replace or skip. Show the person the line being replaced.
- **Budget the projection.** A fixed line cap per rendered file, as Letta does per block, makes "short" a property of the renderer.
- **Do not fight hand-written content.** Render into a marked block or into `.claude/rules/<plugin>-*.md`, and leave the rest of `CLAUDE.md` alone. Hand-written lines that contradict a fact should be reported, not silently rewritten.

### Stop a rule being broken again

- **What IDEAS has.** A `severity` column (hint or hard rule) and deny on PreToolUse.
- **Gap: no counter, so no escalation.** Severity is static in the design, as in hookify. The spec asks for a transition: count violations per rule across sessions, and promote at a threshold.
- **Precondition: the rule must be checkable.** A hook can only block what it can detect. A rule needs a machine-readable trigger (command prefix, path glob, content regex) before it can escalate. Rules without one can only escalate to a louder reminder or to `ask`. Say this in the README.
- **How to count.** A violation is a PreToolUse or PostToolUse whose input matches a rule's forbidden pattern after the rule was announced in that session.
- **Use the reason field.** Deny with `permissionDecisionReason` naming the rule, who set it and why, so Claude can correct course. hookify omits it.
- **Who may promote.** Follow Trail: the agent must not make a rule mandatory on its own word. Promotion comes from the counter or from the person.

### Never keep a secret

- **IDEAS misses this.** It is an "IMPORTANT" rule in the spec and a likely disqualifier.
- **Filter at every write.** Fact text, reasons, quoted commands, failure output and queue files. Refuse and say which kind matched, as Trail does. Do not store raw tool output at all.
- **Never read `.env` values into a fact.** Store "the key is in `.env` as `FOO_KEY`", never the value.
- **Session state counts.** Anything in the project store persists. Temp-dir state, as in the guidelines hook, does not, but should still hold ids and hashes only.
- **The confirmation dialog helps and is not a control.** People approve quickly.

### Where IDEAS is over-engineered

- **OWL and an ontology database.** No acceptance row needs deterministic domain validation, and no surveyed coding tool uses one. Drop it. "User has one Address" is a rule with a reason.
- **Three kinds, three stores.** Rules, guidelines and ontologies differ in length, not in lifecycle. One record type with a `scope` and an optional body is enough; the design chat already reached this.
- **SQLite as the source of truth.** The semantics wanted are append-only records with supersession. One markdown file per fact, or an append-only JSONL, gives the same thing and is diffable, reviewable in a pull request and readable by a judge. A binary database in the repo is none of those, and it merges badly. If SQLite stays, it should be a rebuildable index. Note also that the hook runtime is an assumption: every local example needs `node`, hookify needs `python3`, and whether the judging machine has either is UNVERIFIED.
- **A stdio MCP server for one tool.** Trail and claude-reflect both write through a CLI or command the agent runs. A skill plus a script does the same with less to start and debug. The one thing MCP adds is the elicitation dialog, which has the headless risk above.
- **A model call on PreToolUse.** PreToolUse fires on every tool call. Globs, command prefixes and keyword matches cover the fast path, as the design chat says. A `prompt` hook is also a network call that the README must explain. Keep any judge on UserPromptSubmit or Stop.
- **A local HTTP daemon.** The guidelines hook starts Node and reads every guideline per call without trouble. A daemon adds lifecycle and port problems for no measured need.

### Where IDEAS is right

- **Pairing knowledge with code through globs.** Confirmed by zircon, Cursor, Cline, Windsurf and Claude Code's own rules.
- **Facts change, identity stays.** Graphiti is the same idea in production, and Trail's `replaces` is the file-based version.
- **Separate write and read paths.** Every working system here captures at one moment (prompt, Stop) and recalls at another (PreToolUse, SessionStart).
- **Projections.** Rendering to markdown that Claude Code loads natively gives a recall path that survives hook failure and matches how the harness loads project files.
