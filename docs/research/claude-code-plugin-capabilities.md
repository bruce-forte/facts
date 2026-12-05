# Claude Code plugin capabilities: verified against primary sources

Researched 2026-12-05. Sources: the official docs at `https://code.claude.com/docs/en/` (fetched as `.md` the same day) and the locally installed Claude Code **2.1.337** (`claude --version`, `claude --help`, `claude plugin validate`, `~/.claude/plugins`). Anything not found in those is marked **UNVERIFIED**. "Local obs." means observed on this machine, not documented.

Doc shorthand used in citations:

| Tag | URL |
| :- | :- |
| HOOKS | https://code.claude.com/docs/en/hooks |
| GUIDE | https://code.claude.com/docs/en/hooks-guide |
| MANIFEST | https://code.claude.com/docs/en/plugins/manifest-reference |
| COMPONENTS | https://code.claude.com/docs/en/plugins/components |
| LOADING | https://code.claude.com/docs/en/plugins/loading |
| PCLI | https://code.claude.com/docs/en/plugins/cli-reference |
| MEMORY | https://code.claude.com/docs/en/memory |
| MCP | https://code.claude.com/docs/en/mcp |
| SKILLS | https://code.claude.com/docs/en/skills |
| HEADLESS | https://code.claude.com/docs/en/headless |
| MODS | https://code.claude.com/docs/en/plugins/mods/overview (+ `/api`, `/events`, `/reference`) |
| DIR | https://code.claude.com/docs/en/claude-directory |
| SETUP | https://code.claude.com/docs/en/setup |

## Bottom line

**Can rely on**

- Hooks -> one dispatcher command -> local store is fully supported. A plugin ships `hooks/hooks.json`; hook processes get `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA`, `CLAUDE_PROJECT_DIR` in their environment.
- `additionalContext` works on SessionStart, UserPromptSubmit, **PreToolUse**, PostToolUse, PostToolUseFailure, PostToolBatch, Stop, SubagentStop, SubagentStart. Cap is 10,000 chars per string.
- Blocking: PreToolUse `permissionDecision: "deny"` + reason (reason goes to Claude) holds in every permission mode, including `bypassPermissions`.
- A stdio MCP server in the plugin's `.mcp.json` works; its tool is named `mcp__plugin_<plugin>_<server>__remember`.
- `transcript_path`, `session_id`, `cwd` arrive on every event; UserPromptSubmit carries the user's `prompt` text directly.
- Native `.claude/rules/*.md` with `paths:` is lazy-loaded on Read/Write/Edit of a matching file, and the judging run reads the project's `.claude/` (project + local setting sources are on).

**Cannot rely on**

- **Any install/build step in judging.** `try-plugin` uses `--plugin-dir`, which loads the directory in place; the automatic `npm`/`bun` dependency install only happens when a marketplace plugin is copied into the cache, and even then with `--ignore-scripts` (native modules such as `better-sqlite3` do not compile). The plugin must be runnable as committed.
- **Any runtime.** The docs name no guaranteed runtime (no Node, Bun, Python, `jq`, or `sqlite3` requirement in SETUP "System requirements"). Only a shell is required.
- **PostCompact for re-injection**: it has no output channel. Use `SessionStart` with matcher `compact`.
- **SessionEnd for real work**: 1.5 s shared budget, and plugin hook timeouts do not raise it.
- **`claude --bare -p` with subscription auth**: bare mode never reads OAuth/keychain; it needs `ANTHROPIC_API_KEY`.
- **A stable transcript line schema**: undocumented, and the file "may lag".
- **Prompt hooks talking to the store**: single-turn, no tools.
- **Confirmation dialogs in `-p`**: AskUserQuestion is not offered, `requiresUserInteraction` tools are denied, mod `$.ui.ask` rejects.
- **User-level state in judging**: user settings, user CLAUDE.md, user plugins, claude.ai connectors and auto memory are all off.

**Surprise worth a design decision:** plugins can now be **mods** (JS handlers that run inside Claude Code, declared via `modules` in `hooks/hooks.json`). A mod gets `$.model.complete({model: 'haiku'})` on the session's credentials, `$.tool.register`, `$.ui.ask` (question dialog with a "Chat about this" row), `$.session.messages()`, `$.fs`, `$.store`, and needs no external runtime. See section 8.

## 1. Plugin packaging

**What a plugin can ship** (MANIFEST "Standard layout"; COMPONENTS):

| Component | Default location | Notes |
| :- | :- | :- |
| Manifest | `.claude-plugin/plugin.json` | Optional; `name` is the only required key |
| Skills | `skills/<name>/SKILL.md` | Invoked as `/<plugin>:<name>` |
| Commands | `commands/*.md` | "Prefer `skills/` for new plugins" |
| Agents | `agents/*.md` | `hooks`, `mcpServers`, `permissionMode` in plugin agent frontmatter are ignored |
| Hooks | `hooks/hooks.json` | Must wrap the event map in a top-level `"hooks"` key |
| MCP servers | `.mcp.json` (plugin root) | Same shape as a project `.mcp.json`; `mcpServers` wrapper optional |
| LSP servers | `.lsp.json` | |
| Output styles | `output-styles/` | |
| Workflows | `workflows/*.js` | |
| Themes | `themes/` | experimental key |
| Monitors | `monitors/monitors.json` | Background shell commands; **do not start in `-p`**; experimental key |
| Executables | `bin/` | On the Bash tool's `PATH` while enabled, after the user's own entries |
| Mod module | `modules` array in `hooks/hooks.json` | See section 8 |

Not shippable:

- **CLAUDE.md**: "A `CLAUDE.md` at the plugin root isn't loaded as context, and `claude plugin validate` warns when it finds one. To include instructions that load into Claude's context, put them in a skill." (MANIFEST "Standard layout")
- **`.claude/rules`**: not a plugin component (absent from the layout table). A plugin can only get rules by writing them into the user's project at runtime (section 6).
- **`settings.json` in the plugin**: not in the layout table. UNVERIFIED whether any plugin-level settings file is honoured.

Always-on instruction channels a plugin does have: a SessionStart hook's stdout/`additionalContext`; skill descriptions (listing truncated at 1,536 chars per skill, SKILLS "Frontmatter reference"); **MCP server instructions** (loaded at session start, cut at 4,096 chars, MCP "Tool search for MCP server authors").

**`plugin.json` fields** (MANIFEST "Fields"): `name`, `displayName`, `version`, `description`, `author{name,email,url}`, `homepage`, `repository`, `license`, `keywords`, `metadata`, `icon`, `defaultEnabled`, `engines`, `dependencies`, `network{hosts}`, `userConfig`, `channels`, `skills`, `commands`, `agents`, `hooks`, `mcpServers`, `lspServers`, `outputStyles`, `workflows`, `types`, `experimental{themes,monitors,evals}`. Unknown top-level keys are stripped with a validate warning. `network.hosts` is declarative only ("doesn't allow or block any host") but `claude plugin validate` lists it; useful for the README's "explain every network call" requirement. Setting `version` pins users until it changes.

**Path rules**: every component path starts with `./` and must resolve inside the plugin root. `hooks`, `mcpServers`, `lspServers` merge with the default file; `commands`, `agents`, `outputStyles` replace the default scan; `skills` adds to it.

**`hooks/hooks.json`**: `{"hooks": {"<Event>": [{"matcher": "...", "hooks": [{"type": "command", ...}]}]}}`. A file with only the event map "fails to load" (MANIFEST "`hooks`"). Prefer exec form, which needs no quoting and no shell: `{"type": "command", "command": "node", "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/x.js"]}` (HOOKS "Exec form and shell form").

**Plugin `.mcp.json`** (COMPONENTS "MCP servers"; MCP "Plugin-provided MCP servers"):

- Server appears as `plugin:<plugin>:<server>`; tools as `mcp__plugin_<plugin>_<server>__<tool>`. "A matcher written against the bare server key never fires."
- Started automatically at session start when the plugin is enabled. `${CLAUDE_PLUGIN_ROOT}`, `${CLAUDE_PLUGIN_DATA}`, `${CLAUDE_PROJECT_DIR}` substitute in `command`, `args`, `env` and are exported to the stdio process.
- MCP tools are deferred behind tool search by default ("Only tool names and server instructions load at session start"). To keep `remember` always visible, set `"alwaysLoad": true` on the server entry or `_meta["anthropic/alwaysLoad"]: true` on the tool (MCP "Exempt a server from deferral").
- Tool description cut at 4,096 chars when loaded upfront.

**Environment variables** (MANIFEST "Environment variables"):

| Variable | Resolves to |
| :- | :- |
| `${CLAUDE_PLUGIN_ROOT}` | Absolute path of the installed version. "changes when the plugin updates, so don't write state there" |
| `${CLAUDE_PLUGIN_DATA}` | `~/.claude/plugins/data/<id>/`, created on first reference, kept across updates, **deleted on uninstall** unless `--keep-data`. `<id>` is the plugin id with non `[A-Za-z0-9_-]` replaced by `-` |
| `${CLAUDE_PROJECT_DIR}` | The project root |

Exported to hook, MCP stdio and LSP processes. **Not** present in commands Claude runs through the Bash tool. Hook processes also get `CLAUDE_PLUGIN_OPTION_<KEY>` per `userConfig` option, and `CLAUDECODE=1` (env-vars page).

**Where to persist per-project state.** The docs offer only `${CLAUDE_PLUGIN_DATA}`, which is per plugin and per machine, not per project. Consequences:

- Under `--plugin-dir` the plugin id is `<name>@inline` (PCLI "Flags that load a plugin for one session"), so the data dir is presumably `~/.claude/plugins/data/<name>-inline/`; under a marketplace install it is `<name>-<marketplace>`. Inferred from the documented sanitising rule, UNVERIFIED by test. Memory stored there would not carry between the two install modes.
- State keyed by project inside `CLAUDE_PLUGIN_DATA` is invisible to the user and dies on uninstall.
- State under `${CLAUDE_PROJECT_DIR}/.claude/<plugin>/` is the same path in both install modes, survives uninstall, and is easy to document in the README ("what it writes where"). This is the safer default for the store; the docs neither recommend nor forbid it.

**Install and build steps** (LOADING "Node.js package dependencies"):

- `/plugin install <name> --marketplace <owner>/<repo>` is real (PCLI; requires v2.1.275 in-session, v2.1.292 from the shell). It adds the marketplace, then copies the plugin into `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`.
- On that copy Claude Code auto-installs Node dependencies **only if** the plugin root has `package.json` plus `package-lock.json` / `npm-shrinkwrap.json` (lockfileVersion 2 or 3) or a text `bun.lock`. It runs the matching package manager "from the user's PATH" with `--ignore-scripts`, registry packages only, 60 s timeout. "dependencies that build native modules in those scripts download but don't compile". If it fails or is skipped "the plugin still loads".
- **`--plugin-dir` loads in place and gets no dependency install**: "For a relative-path plugin loaded in place ... Claude Code doesn't install the dependencies into the source directory." (same rule section lists `--plugin-dir` as in-place under "In-place and copied plugins").
- No plugin-defined install or build script exists. The documented workaround is a SessionStart hook that runs `npm install` into `${CLAUDE_PLUGIN_DATA}` (COMPONENTS "Install dependencies into the data directory").
- Conclusion: **zero-build**. Commit a bundled single-file script or vendored pure-JS code. No native addons.

**Runtimes**: SETUP "System requirements" lists OS, RAM, network, and "Shell: Bash, Zsh, PowerShell, or CMD". Node.js 22+ is required only for the optional npm install method of Claude Code itself. Doc examples call `node`, `jq`, Python freely but note "install `jq` and make sure it is on your `PATH`". So no runtime is guaranteed; `node` is the most defensible assumption for a Claude Code audience but is **UNVERIFIED** for the judging machine. (Node's built-in `node:sqlite` would avoid a native dependency; its availability by Node version is from my own knowledge, not these docs: UNVERIFIED.)

## 2. Hooks

**All events today** (HOOKS "Hook lifecycle"): SessionStart, Setup, UserPromptSubmit, UserPromptExpansion, PreSkillShellCommand, PreToolUse, PermissionRequest, PermissionDenied, PostToolUse, PostToolUseFailure, PostToolBatch, Notification, MessageDisplay, SubagentStart, SubagentStop, TaskCreated, TaskCompleted, Stop, StopFailure, TeammateIdle, InstructionsLoaded, ConfigChange, CwdChanged, DirectoryAdded, FileChanged, WorktreeCreate, WorktreeRemove, PreCompact, PostCompact, PreModelSwitch, PostModelSwitch, Elicitation, ElicitationResult, SessionEnd.

**Common input** (HOOKS "Common input fields"): `session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode` (not on all events), `effort`, `hook_event_name`; plus `agent_id` / `agent_type` inside subagents. Plugin hooks also fire inside subagents.

**Universal JSON output** (HOOKS "JSON output"): `continue` (false stops Claude entirely), `stopReason`, `systemMessage` (warning shown to the **user**), `terminalSequence`, `suppressOutput` ("Has no effect"). Hooks cannot open `/dev/tty`.

**Per-event detail for the events the design needs:**

| Event | Matcher on | Extra input | Output it honours |
| :- | :- | :- | :- |
| SessionStart | `startup`, `resume`, `clear`, `compact`, `fork` | `source`, optional `model`, `session_title` | plain stdout or `additionalContext` (before first prompt), `initialUserMessage` (`-p` only), `sessionTitle`, `watchPaths`, `reloadSkills`. No blocking. Only `command` and `mcp_tool` types |
| UserPromptSubmit | none | `prompt` (pastes expanded) | plain stdout or `additionalContext`; `decision: "block"` + `reason` (reason shown to user, not Claude); `sessionTitle`. Cannot rewrite the prompt. Default timeout 30 s. Also fires on scheduled tasks, background subagent reports, cross-session messages |
| PreToolUse | tool name | `tool_name`, `tool_input`, `tool_use_id`, `mcp_server` for MCP tools | `permissionDecision` allow/deny/ask/defer, `permissionDecisionReason`, `updatedInput` (replaces whole input), `additionalContext` |
| PostToolUse | tool name | `tool_input`, `tool_response`, `duration_ms` | `decision: "block"` + `reason` (added next to result), `additionalContext`, `updatedToolOutput` |
| PostToolUseFailure | tool name | `error`, `is_interrupt`, `duration_ms` | `additionalContext`. Does not fire for permission denials or validation rejections |
| PostToolBatch | none | `tool_calls[]` with serialized results | `additionalContext` (once before next model call), `decision: "block"` |
| Stop | none | `stop_hook_active`, `last_assistant_message`, `background_tasks`, `session_crons` | `decision: "block"` + `reason`, or `additionalContext` (both continue the turn). 8 consecutive continuations cap |
| SubagentStop | agent type | as Stop plus `agent_transcript_path` | as Stop, text goes to the subagent |
| PreCompact | `manual`, `auto` | `trigger`, `custom_instructions` | stdout becomes instructions for the summary; exit 2 / `decision: "block"` blocks compaction |
| PostCompact | `manual`, `auto` | `trigger`, `compact_summary` | **none** ("no decision control") |
| SessionEnd | reason | `reason` | none; output discarded; 1.5 s budget |
| InstructionsLoaded | `load_reason` | `file_path`, `memory_type`, `load_reason` (`session_start`, `nested_traversal`, `path_glob_match`, `include`, `compact`), `globs`, `trigger_file_path` | none; async, observability only |
| FileChanged | literal filenames | `file_path`, `event` (`change`/`add`/`unlink`) | `watchPaths`, `systemMessage`. No context for Claude, no blocking. Watch list seeded by matcher or by `watchPaths` from SessionStart/CwdChanged |
| CwdChanged | none | `old_cwd`, `new_cwd` | `watchPaths`, `systemMessage` |

**PreToolUse `additionalContext`: supported.** "`additionalContext` | String added to Claude's context alongside the tool result" (HOOKS "PreToolUse decision control"). Note the placement: "PreToolUse, PostToolUse, PostToolUseFailure, and PostToolBatch: next to the tool result" (HOOKS "Add context for Claude"). A PreToolUse hint therefore arrives with the result of the call it was attached to; it cannot change that call. To change the current action, deny with a reason (Claude sees the reason and retries) or use `updatedInput`.

**Deny semantics**: precedence across hooks is `deny` > `defer` > `ask` > `allow`. "a hook that returns `permissionDecision: "deny"` blocks the tool even in `bypassPermissions` mode" (GUIDE "Hooks and permission modes"). `ask` shows the reason in the permission prompt labelled `[plugin:<name>]`; in a `-p` run with no one to answer the call is denied and Claude reads the reason.

**Exit codes** (HOOKS "Exit code output", "Exit code 2 behavior per event"): 0 = success, stdout parsed as JSON only if it is exactly one JSON object; 2 = blocking error with stderr as the reason on events that can block (PreToolUse, UserPromptSubmit, Stop, SubagentStop, PreCompact, PostToolBatch and others), on PostToolUse/PostToolUseFailure stderr is shown to Claude; any other code = non-blocking error, the action proceeds. **Fail-open by default**: a crashed or timed-out PreToolUse hook lets the call through unless the handler sets `"onFailure": "block"` (v2.1.295+). Plain-text stdout reaches Claude only on UserPromptSubmit, UserPromptExpansion, SessionStart, PostModelSwitch.

**Size cap**: "A hook's `additionalContext`, `systemMessage`, and `initialUserMessage` strings, and its plain stdout, are capped at 10,000 characters"; measured per string, per hook. Over the limit the text is saved to a file and replaced by the path plus a preview "of up to the first 2,000 characters"; "Claude Code doesn't ask Claude to read the file". No setting raises it (HOOKS "JSON output").

**Phrasing**: "Write the text as factual statements rather than imperative system instructions ... Text framed as out-of-band system commands can trigger Claude's prompt-injection defenses" (HOOKS "Add context for Claude"). Injected rules should read as project facts.

**Resume behaviour**: injected text is saved in the transcript and replayed on `--resume`; mid-session hooks are not re-run for past turns, SessionStart is (`source: "resume"`). Per-session dedupe state must therefore survive resume and reset on `source: "compact"`.

**Timeouts** (HOOKS "Common fields"): default 600 s for `command`/`http`/`mcp_tool`, 30 s for `prompt`, 60 s for `agent`; lowered to 30 s on UserPromptSubmit; SessionEnd shares 1.5 s and "Timeouts set on plugin-provided hooks don't raise the budget". Matching hooks for one event run in parallel.

**Transcript**: `transcript_path` is on every event. Documented as "Path to conversation JSON. The transcript file is written asynchronously and may lag the in-memory conversation"; examples end in `.jsonl`; DIR "Application data" describes `projects/<project>/<session>.jsonl` as "messages, tool calls, and tool results, plus the system prompt, tool definitions, and parameters of the requests". The **per-line schema is not documented** (UNVERIFIED as a contract). Local obs. on 2.1.337: one JSON object per line with a `type` field; `type: "user"` lines carry `message.content` as a string or a list of `text` / `tool_result` blocks, alongside many non-message line types. So a hook can read prior user messages, but should tolerate unknown shapes; capturing `prompt` from UserPromptSubmit and `last_assistant_message` from Stop into our own store is the documented, stable route. Transcripts can contain secrets (DIR "Plaintext storage"), which matters for the never-keep-a-secret rule if text is copied out of them.

## 3. Hook types and filtering

Five types exist (HOOKS "Hook handler fields"): `command`, `http`, `mcp_tool`, `prompt`, `agent`.

**Event support** (HOOKS "Prompt-based hooks"):

- All five: PermissionDenied, PostToolBatch, PostToolUse, PostToolUseFailure, PreToolUse, Stop, SubagentStop, TaskCompleted, TaskCreated, TeammateIdle, UserPromptExpansion, UserPromptSubmit.
- `command`, `http`, `mcp_tool` only: ConfigChange, CwdChanged, DirectoryAdded, Elicitation, ElicitationResult, FileChanged, InstructionsLoaded, MessageDisplay, Notification, PostCompact, PostModelSwitch, PreCompact, PreModelSwitch, PreSkillShellCommand, SessionEnd, StopFailure, SubagentStart, WorktreeCreate, WorktreeRemove.
- SessionStart: `command` and `mcp_tool` only. Setup: `command` only. PermissionRequest: all but `agent`.

**Prompt hooks**: fields `prompt` (`$ARGUMENTS` = hook input JSON), `model`, `timeout`, `continueOnBlock`. Model "Defaults to the model Claude Code uses for background functionality"; `model` is configurable. The model-config page's env table gives `ANTHROPIC_DEFAULT_HAIKU_MODEL` as "The model to use for `haiku`, or background functionality", so the default is the Haiku-class model. Single-turn: "The model's only job is to return its decision as JSON" (`{ok, reason, impossible}`). **No tool or MCP access.** A prompt hook can only allow or block; it cannot return `additionalContext`. On UserPromptSubmit `ok: false` ends the turn; on PreToolUse it denies (set `continueOnBlock: true` to feed the reason back).

**Agent hooks**: experimental ("may change"). A subagent "can use tools like Read, Grep, and Glob", up to 50 turns, returns `{ok, reason}`. Whether it can reach MCP servers: **UNVERIFIED** (the guide says "and use other tools" without listing them).

**`mcp_tool` hooks can call the plugin's own server**: `server` takes "the scoped name `plugin:<plugin-name>:<server-name>`" (HOOKS "MCP tool hook fields"). `input` string values support `${path}` substitution from the hook input, e.g. `"${tool_input.file_path}"`. The tool's text result is parsed exactly like command stdout, so it can return `additionalContext` or a deny. No model in between. Limits: **skipped on SessionStart at launch and on Setup** ("no MCP client context"); a tool `isError` is non-blocking unless `onFailure: "block"`; an unreadable or oversized answer on PreToolUse refuses the call. This gives a no-process-spawn path into a long-lived server process that already holds the store open.

**HTTP hooks**: POST the input JSON to `url`, read the same JSON output from a 2xx body. No documented way for a plugin to start a daemon for it other than a hook or a monitor (monitors do not start in `-p`).

**Filtering**:

- `matcher` (group level): exact name, `|`/`,` list, or unanchored JS regex if it contains other characters. Per-event meaning in the table in section 2.
- `if` (handler level): one permission rule, e.g. `"Bash(git *)"`, `"Edit(src/**)"`, `"Write(*.ts)"`. Evaluated before the process is spawned. Only on PreToolUse, PostToolUse, PostToolUseFailure, PermissionRequest, PermissionDenied, PreSkillShellCommand; "On other events, a hook with `if` set doesn't run". Argument patterns work for Bash/PowerShell/Monitor (command), Read/Edit/Write/NotebookEdit (file path), Grep/Glob (pattern). No `&&`/`||`; one handler per rule. Best-effort for Bash. Since the rule set is static JSON, `if` cannot express rules learned at runtime; dynamic scoping stays in the dispatcher.
- `async: true` (command only): runs in the background, cannot block, output delivered "on the next conversation turn"; killed at `-p` teardown. `asyncRewake: true`: background, wakes Claude on exit 2.
- `once`: "Only honored for hooks declared in skill frontmatter; ignored in settings files" and so in plugin `hooks/hooks.json`.
- `onFailure: "block" | "continue"`, `statusMessage`, `shell`, `timeout`.

## 4. Calling a model from a command hook

The docs give a command hook **no model credentials and no model API**. Options:

| Option | What the docs say |
| :- | :- |
| `type: "prompt"` hook | Built in, uses session auth, Haiku-class by default. Allow/block only, no store access, cannot inject context |
| `claude -p --model haiku` from the hook | Not documented as a pattern. Without `--bare` it "discovers and loads [hooks, skills, MCP servers, CLAUDE.md] as an interactive session would" (HEADLESS "Start faster with bare mode"), so an installed copy of our plugin would fire its hooks inside the child: recursion risk |
| `claude --bare -p` | Skips hooks, plugins, MCP, CLAUDE.md, auto memory, but "never reads OAuth credentials or the system keychain"; needs `ANTHROPIC_API_KEY` or `apiKeyHelper`. Unusable for subscription users |
| Direct API call | Needs the user's API key (a `userConfig` option with `sensitive: true` is the documented way to collect one). A network call the README must explain |
| Mod `$.model.complete` | "Both calls use the session's credentials, so they bill to the user's plan, API key, or cloud provider" (MODS api "Call a model"). Takes `model: 'haiku'`, `system`, `prompt`, `maxTokens` (default 1024), `timeoutMs` |

If `claude -p` is used anyway, the flags that exist for isolating the child (local `claude --help`, cli-reference): `--setting-sources ""` (drops user/project/local settings and with them installed plugins and CLAUDE.md; try-plugin's own comments confirm the CLAUDE.md effect), `--settings '{"disableAllHooks": true}'` (documented in HOOKS "Disable or remove hooks" as the per-run hook kill switch), `--strict-mcp-config`, `--tools ""`, `--disable-slash-commands`, `--no-session-persistence`, `--model haiku`, `--max-budget-usd`. Hook processes have `CLAUDECODE=1` set, and an env guard of our own in the child is a cheap second defence. Whether this combination preserves subscription auth, and its latency, are **UNVERIFIED** (not tested here; no doc states it). Also note auto memory cannot be turned on in "a session that another Claude Code session started" (MEMORY), which is harmless here.

## 5. Asking the user to confirm a fact

| Mechanism | Deterministic? | Interactive behaviour | `-p` behaviour | Source |
| :- | :- | :- | :- | :- |
| MCP tool flagged `_meta["anthropic/requiresUserInteraction"]: true` | Yes | Permission prompt "on every call Claude makes, even in `acceptEdits`, `auto`, and `bypassPermissions`", no "don't ask again", allow rules and hook `allow` cannot skip it. Approve or deny only | Denied | MCP "Require approval for a specific tool" |
| PreToolUse `permissionDecision: "ask"` on `mcp__plugin_<p>_<s>__remember` | Yes | Prompt shows `permissionDecisionReason`, labelled `[plugin:<name>]`. Approve or deny only | Denied; Claude reads the reason | HOOKS "PreToolUse decision control" |
| MCP elicitation (form mode) from the `remember` tool | Yes | "Claude Code displays an interactive dialog in the terminal" with server-defined fields, so the user can edit the fact text. Form mode is declared on every connection | Cancelled under `--permission-prompts none`; otherwise UNVERIFIED | MCP "Respond to MCP elicitation requests" |
| Elicitation / ElicitationResult hooks | n/a | For answering or declining an elicitation programmatically; not a way to ask | n/a | HOOKS "Elicitation" |
| AskUserQuestion tool | No, Claude decides | A skill or `additionalContext` can tell Claude to use it; nothing forces it. "Command hooks ... can't trigger `/` commands or tool calls" | "offers them only when the run has a permission host"; removed under `--permission-prompts none` | HOOKS "Tools that require user interaction"; GUIDE "Limitations" |
| Mod `$.ui.ask(question, options)` | Yes | Shows the question "in the dialog Claude uses to ask you something", adds a free-text row and a "Chat about this" row; resolves to the label or typed text | Rejects | MODS events "Hold a tool call until the user decides" |

Ranking for reliability: the `requiresUserInteraction` flag is the only one documented to hold in every permission mode. Elicitation is the only stdio-MCP route that lets the user **edit** the fact. The mod route matches the yes / no / talk-about-this dialog in IDEAS.md almost literally. Also relevant: with user settings off (judging), an unapproved MCP tool call already goes through the normal permission prompt in default mode, so some confirmation appears even with no extra work. All of these fail closed in `-p`, so the write path needs a non-interactive fallback (for example store as unconfirmed).

Whether the permission prompt renders the full tool input (the fact text) legibly: UNVERIFIED.

## 6. Memory loading and the "markdown projection" idea

**When things load** (MEMORY "How CLAUDE.md files load", "Organize rules with `.claude/rules/`", "Auto memory"):

| File | Loaded |
| :- | :- |
| `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md` in cwd and every directory above | At launch, concatenated root-down; local after project |
| `CLAUDE.md` / `CLAUDE.local.md` in subdirectories | On demand, "once Claude reads, writes, or edits another file in that subdirectory" (including `cat`/`head` of a single file) |
| `@path` imports | With the importing file; max depth 4; imports outside the working directory need a one-time approval dialog. "Imports ... don't reduce its context cost" |
| `.claude/rules/**/*.md` without `paths` | At launch, same priority as `.claude/CLAUDE.md` |
| `.claude/rules/**/*.md` with `paths:` | **Lazily**: "A path-scoped rule loads when Claude uses the Read, Write, or Edit tool on a matching file", or a Bash read such as `cat`/`head` |
| `~/.claude/rules/` | User-level, before project rules (off in judging) |
| Auto memory `MEMORY.md` | First 200 lines or 25 KB at session start; topic files on demand. Off under `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` |

Other facts that matter:

- Rule frontmatter: "`paths` is the only field Claude Code reads from a rule; any other field is ignored without an error. Claude Code removes the frontmatter before loading the rule into context." Extra keys (id, source, expiry) can therefore sit in frontmatter at no context cost.
- "Block-level HTML comments ... in CLAUDE.md files are stripped before the content is injected". Stated for CLAUDE.md; for rules files UNVERIFIED.
- Size: "target under 200 lines per CLAUDE.md file"; files over 4 MiB are skipped; on-demand files (path-scoped rules, nested CLAUDE.md) are cut at 40,000 characters on a 200K window. A `paths` list shares a budget of 1,000 brace-expanded patterns.
- Compaction: root CLAUDE.md is re-read and re-injected; "rules with `paths:` frontmatter load again on demand".
- Delivery: "CLAUDE.md content is delivered as a user message after the system prompt"; "They aren't enforced configuration. To block an action regardless of what Claude decides, use a PreToolUse hook".
- "Project rules are skipped if you exclude `project` from `--setting-sources`". Judging keeps `project` on.
- `InstructionsLoaded` reports every load with `load_reason`, `globs` and `trigger_file_path`: a free signal for which projected rule was actually used.
- Whether a rule file created mid-session is picked up without a restart: **UNVERIFIED**. The only hint is for nested CLAUDE.md ("To test a new one, create it from your shell ... then ask Claude to read a file in that subdirectory").

**Could the plugin just write `.claude/rules/<x>.md` with `paths:`?** Yes, mechanically, and judging will load them.

| | Native rules files | Hook injection |
| :- | :- | :- |
| Folder / file scoping | Built in, lazy, zero runtime cost | Dispatcher must match paths itself |
| Task or moment scoping (a Bash command, a prompt topic, before a commit) | No. Triggers only on Read/Write/Edit/`cat` of a matching file | Yes (UserPromptSubmit, PreToolUse on Bash, Stop) |
| Expiry, conditions, staleness | None; the file must be rewritten or deleted by the plugin | Decided per event from the store |
| Blocking repeat violations | No ("context, not enforced configuration") | Yes (PreToolUse deny) |
| Provenance (who, when, why) | Only as prose in the body, which costs context | Kept in the store, shown when relevant |
| Survives plugin uninstall, visible in git, reviewable | Yes | No |
| Works after compaction | Reloads on next matching file touch | Needs SessionStart `compact` re-injection |
| Risk | Edits user-owned files; duplicates and contradictions accumulate unless the plugin owns and regenerates its own files; mid-session pickup unverified | Fail-open on hook errors; 10,000-char cap; injected text replayed stale on resume |

The acceptance criterion "Keep the instructions clean ... Keep the files short, with no duplicates" suggests instruction files are inspected, which favours a hybrid: the store is the source of truth, a small set of plugin-owned rules files is regenerated from it for durable path-scoped rules, and hooks handle task/moment scoping, expiry, staleness and blocking.

## 7. How the plugin is run in judging, and what `./check` verifies

**`try-plugin`** (read in full) ends with:

```
CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 ENABLE_CLAUDEAI_MCP_SERVERS=false \
  exec claude --setting-sources project,local --plugin-dir "$repo/solution" "$@"
```

run from inside the target project, after `unset CLAUDE_CODE_PLUGIN_DIRS`. docs/INSTRUCTIONS.md says of this setup: "That's how we run our plugin in the final round."

| Aspect | State |
| :- | :- |
| Plugin source | `--plugin-dir <abs path>/solution`: loaded **in place**, session-only, id `<name>@inline`. No cache copy, **no dependency install** |
| User settings (`~/.claude`): CLAUDE.md, hooks, plugins, skills, MCP servers, permission allow rules | Off |
| Project `.claude/settings.json`, `CLAUDE.md`, `.claude/rules/` | On |
| Project `.claude/settings.local.json`, `CLAUDE.local.md` | On |
| Auto memory | Off (`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`) |
| claude.ai connectors | Off |
| Plugin's own MCP servers | On (the script deliberately omits `--strict-mcp-config`) |
| A CLAUDE.md in a folder above the project | Still loads (found by walking up, not via settings) |
| Mode | Interactive by default. `"$@"` passes any flag through, so `-p` or `--resume` is possible. Whether judges use `-p`: unknown |
| Refuses | A target inside this repo; a missing `claude` binary |

Design consequences: no reliance on user-level files; no reliance on Claude's auto memory as a fallback; everything must work from a plain checkout of `solution/`; the script's own comment anticipates "a plugin that writes what it learned into CLAUDE.md" and keeps project sources on for that reason; with no user allow rules, the plugin's MCP tool calls will hit the default permission prompt in interactive runs.

**`./check`** (read in full) prints PASS/WARN/FAIL and exits 1 on any FAIL:

| Check | Rule | Severity |
| :- | :- | :- |
| Plugin valid | `claude plugin validate solution` exits 0. Warnings still pass (current state: "Validation passed with warnings", icon missing) | FAIL, or WARN if `claude` is absent |
| Plugin non-empty | At least one file in `solution/` besides `.claude-plugin/plugin.json` | FAIL |
| README | `README.md` at repo root exists, non-empty, and has no line matching `^# Never say it twice`. **There is currently no root README.md, so this fails today** | FAIL |
| Work log | `.worklog/` exists with entries named `<UTC time>Z-<words>.md`; entries committed; `CLAUDE.md` still contains the work-log sentence | WARN |
| No secrets | Over every committed or untracked-not-ignored file: secret-looking filenames (`.env*`, `*.pem`, `id_rsa`, `credentials.json`, ...) and content regexes for Anthropic/GitHub/npm/AWS/Slack keys, private-key headers, URLs with embedded `user:password@`, and `Bearer <20+ chars>` | FAIL |
| Work log privacy | Email addresses, home-directory paths | WARN |

The secrets scan covers the whole repo, including test fixtures and docs: a fixture containing a realistic fake key or a URL with inline credentials fails the hand-in. It does not run the plugin, does not use `claude -p`, and does not check behaviour.

Separately, `claude plugin validate` on the repo prints an "Advice" block until the README contains an install line of the form `/plugin install <name> --marketplace <owner>/<repo>` (PCLI "Advice on the README"); advice does not change the verdict.

## 8. Not in the brief: mods

A mod is "a plugin whose code registers event handlers" that "run inside Claude Code" (MODS overview). Files: `hooks/hooks.json` with `"modules": ["./register.js"]` (the same file can also hold settings hooks under `hooks`), and an ES module exporting `register(on, options)`. On by default from v2.1.287; local version is 2.1.337 and a built-in mod (`cc-plugin-easel`) is active in this very session.

| Need in our design | Mod capability | Source |
| :- | :- | :- |
| Decision model | `$.model.complete({model: 'haiku', system, prompt, maxTokens, timeoutMs})` on session credentials; `$.model.fork` reuses the conversation and its prompt cache | MODS api "Call a model" |
| `remember` tool | `$.tool.register({name, description, inputSchema})`, handled in a `tool.call` hook; tool name `mcp__<plugin>__<name>`; `isDeferred: false` to load upfront | MODS api "Add a tool" |
| Confirm before saving | `$.ui.ask(question, options)` | MODS events |
| Inject on prompt | `prompt.submit` hook returns `next({...e, context: [...]})` | MODS events "Rewrite or add to a prompt" |
| Block a tool call | `tool.call` returns `{deny: reason}`; `tool.check` returns `{decision: 'deny', reason}` | MODS events |
| Read prior messages | `$.session.messages()` returns `{role, text, toolUses}` (newest 4,096) | MODS api, reference "Limits" |
| Storage | `$.fs.read/write` (4 MiB per file, non-atomic), `$.store` (4 MiB JSON, but dropped when no session touches it for `cleanupPeriodDays`), `$.process.run([...])`, `$.wasm.compile` (64 MiB) | MODS api, interface "Keep state" |
| Classic events | `on('classic.Stop', ...)` etc. | MODS events "Handle the settings hook events" |

Constraints: "The hooks module itself has no Node.js APIs, no timer globals"; a hook's own execution time is capped at 10 s (time inside `$.ui.ask`, `next`, and API calls excluded); a throwing or timed-out hook is skipped (fail-open) unless a `.catch` handler is chained; runs in `-p` ("Hooks run: Yes", draws nothing); stopped by `disableAllHooks`, `--bare`, `--safe-mode` and by org policy; `classic.*` hooks in a user-installed mod do not run where the built-in guard loads. SQLite inside a mod would need a WASM build or the `sqlite3` CLI; neither is confirmed. The exact event and method signatures live in a `.d.ts` on GitHub that I did not read: details beyond what the doc pages quote are UNVERIFIED. Whether the judges' Claude Code version supports mods is unknown; a `hooks.json` that carries both `modules` and classic `hooks` is the documented way to ship both.

## Corrections to the earlier research session

Claims from `docs/research/architecture-research.session.md`:

| # | Claim | Verdict | Note |
| :- | :- | :- | :- |
| 1 | Prompt-based and agent-based hooks exist | CONFIRMED | HOOKS "Hook handler fields" |
| 2 | A prompt hook is a single-turn check answered with `ok: true/false` | CONFIRMED | Schema is `{ok, reason, impossible}` |
| 3 | Prompt hooks default to Haiku | CONFIRMED (indirectly) | Docs say "the model Claude Code uses for background functionality"; the env table ties that to the `haiku` alias |
| 4 | Prompt hooks accept a `model` override | CONFIRMED | |
| 5 | Agent hooks get Read, Grep, Glob | CONFIRMED | Experimental; up to 50 turns; 60 s default timeout |
| 6 | Stop hook `decision: "block"` + reason makes Claude keep working | CONFIRMED | Also `additionalContext` continues the turn; capped at 8 consecutive continuations |
| 7 | UserPromptSubmit can enrich via `additionalContext` | CONFIRMED | Plain stdout works too. It cannot rewrite the prompt |
| 8 | Check `stop_hook_active` to avoid loops | CONFIRMED | |
| 9 | A command or HTTP hook can call any model | CONFIRMED in principle | The docs provide no credentials to the hook; see section 4 |
| 10 | The prompt-hook judge cannot call tools or MCP | CONFIRMED | |
| 11 | `mcp_tool` hook: server, tool, input with `${path}`; result parsed like command stdout | CONFIRMED | For our own server the name is `plugin:<plugin>:<server>`. Skipped on SessionStart at launch |
| 12 | Agent hooks can reach MCP servers | UNVERIFIED | Still not stated either way |
| 13 | PreToolUse fires on every tool call; UserPromptSubmit and Stop once per turn | CONFIRMED | HOOKS "Hook lifecycle". UserPromptSubmit also fires on some non-typed turns |
| 14 | SessionStart **and PostCompact** can re-inject always-on rules | WRONG for PostCompact | PostCompact has no output. Use SessionStart with matcher `compact` (GUIDE "Re-inject context after compaction") |
| 15 | HTTP hooks are supported, so run a local daemon | HALF | HTTP hook type CONFIRMED. No documented daemon lifecycle for a plugin; monitors do not start in `-p`. An `mcp_tool` hook into the plugin's own stdio server gives a long-lived process without a daemon |
| 16 | Context strings max 10,000 chars, longer ones diverted to a file with a preview | CONFIRMED | Preview is the first 2,000 chars; Claude is not told to read the file |
| 17 | PreToolUse accepts `additionalContext` | CONFIRMED | Delivered next to the tool result, so it does not affect the call it rides on |
| 18 | Deny-with-reason works on PreToolUse | CONFIRMED | Holds in every permission mode |
| 19 | Dedupe by `session_id`, reset after compaction | CONFIRMED as feasible | `session_id` on every event; compaction visible via SessionStart `source: "compact"` or PostCompact. Injected text is replayed on resume |
| 20 | Keep the PreToolUse fast path free of model calls | Sound | `if` and `matcher` filter before any process spawn, but only for static patterns |
| 21 | Expose a `remember` tool on an MCP server | CONFIRMED feasible | Needs `alwaysLoad` to avoid tool-search deferral |
| 22 | (IDEAS.md) stdio transport for the plugin's MCP server | CONFIRMED | Started automatically with the plugin |
| 23 | (IDEAS.md) A dialog where the user picks yes / no / talk about this | CONFIRMED feasible | Closest matches: mod `$.ui.ask`, or MCP elicitation; see section 5. None work in `-p` |

## Open items to test before committing to the design

1. Is `node` (and which version) present on the judging machine; does the judging Claude Code version support mods (v2.1.287+) and `onFailure` (v2.1.295+)?
2. Actual value of `CLAUDE_PLUGIN_DATA` under `--plugin-dir`.
3. Does a `.claude/rules/*.md` file written mid-session load without a restart?
4. Latency and auth behaviour of a nested `claude -p --model haiku` under subscription login.
5. How the permission prompt and the elicitation form render the fact text; elicitation behaviour in plain `-p`.
6. Whether judges run interactively or with `-p`.
