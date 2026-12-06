# Prototype results: what was checked in a running Claude Code

Run 2026-12-06 on Linux with Claude Code 2.1.337 and Python 3.14 (plus Python 3.9.25 through `uv` where stated). The probe is a throwaway plugin in [`prototypes/probe/`](../../prototypes/probe/): hooks that log every payload and answer with marked text, and a stdlib MCP server with three test tools. The automatic runs used non-interactive `claude -p` with the Haiku model in a scratch git project, with the same flags as `try-plugin`.

Limits: one machine, one Claude Code version, Linux only. Nothing here was run on macOS. What a person sees in a dialog is not covered; that is the checklist in the probe's README.

## Confirmed

| Question | Result | Evidence |
| :- | :- | :- |
| Does SessionStart `additionalContext` reach Claude? | Yes | Claude repeated the start codeword and named the hook. |
| Does UserPromptSubmit carry the typed text, and does its `additionalContext` reach Claude? | Yes | `prompt` held the full prompt; Claude repeated the codeword. |
| Does PreToolUse `additionalContext` reach Claude? | Yes, with the tool result | Claude reported it "after step 1", next to the Read result. |
| Does PreToolUse `deny` hold in `bypassPermissions`? | Yes | The Bash call never ran (no PostToolUse event); Claude quoted the reason. |
| Does PostToolUseFailure fire with the error, and can it add context? | Yes | `error` held the exit code and stderr; Claude repeated the codeword. |
| Does Stop `additionalContext` continue the turn? | Yes | Claude wrote one more message; the second Stop had `stop_hook_active: true`. |
| Do subagent hook payloads carry `agent_id`? | Yes | SubagentStart, the subagent's PreToolUse and SubagentStop had `agent_id` and `agent_type`; main-session events had neither. |
| Do MCP server `instructions` reach Claude when the tools are deferred? | Yes | Claude quoted both servers' codewords without calling a tool. |
| Does `alwaysLoad: true` in the plugin's `.mcp.json` load the tools upfront? | Yes | The "always" server's tools were in the tool list; the other server's needed tool search. |
| Does Claude find a deferred tool when the instructions tell it to? | Yes | It loaded the tool with tool search and called it. |
| Does Claude Code declare MCP elicitation? | Yes | `initialize` carried `elicitation: {form: {}, url: {}}`; protocol version `2025-11-25`. |
| Can a plugin hook approve the plugin's own MCP tool? | Yes | In default permission mode the tool with a PreToolUse `allow` ran; the same tool on the other server was refused with "you haven't granted it yet". |
| Does `merge=union` work from `.facts/.gitattributes`? | Yes | Merge and rebase of two branches that both appended kept all lines, no conflict. |
| Do the probe scripts compile on Python 3.9? | Yes | `py_compile` under 3.9.25. |

## Findings that change the design

1. **Without a hook `allow`, every `remember` call stops at a permission prompt.** In default permission mode an unapproved MCP tool is not run. "Save silently with a one-line notice" therefore needs a PreToolUse hook that allows our own tools. The same hook is where a doubtful fact can be turned into a prompt (`ask`) instead.
2. **UserPromptSubmit also fires for text nobody typed.** When the subagent finished, the hook received a `prompt` that began with `<task-notification>`. This confirms the "what did the person type" filter is required before any quote check or capture nudge.
3. **`fastjsonschema` 2.22.3 does not run on Python 3.9** (`TypeError` on `str | None`; its metadata says `>=3.10`). Versions 2.21.2, 2.21.1 and 2.20.0 run on 3.9.25 and validate correctly. Vendor 2.21.2 and pin it.
4. **Under `--plugin-dir`, `CLAUDE_PLUGIN_DATA` is `~/.claude/plugins/data/<name>-inline`.** It differs from a marketplace install, as research guessed. We do not use it.
5. **Non-interactive runs:** a tool flagged `requiresUserInteraction` failed with "MCPTool requires permission", and an elicitation came back as `{"action": "cancel"}`. Both match the docs. Sessions are interactive only, so this is a note, not a problem.
6. **Claude Code first sends `server/discover`** (protocol `2026-07-28`) before `initialize`. Answering with "method not found" was accepted and it fell back to `initialize`. Our server must tolerate unknown methods.
7. **Hook environment** includes `CLAUDE_PROJECT_DIR`, `CLAUDE_PLUGIN_ROOT`, `CLAUDE_CODE_SESSION_ID` and `CLAUDE_CODE_SESSION_ATTENDED` (`0` in these runs). The last could tell us whether a person is present; what it reads in an interactive session is not checked.

## Interactive checks (done by the project owner, 2026-12-06)

Raw screens and logs are in the probe's README under "Results". The session ran Claude Code interactively in another project, in `auto` permission mode.

| Check | Result |
| :- | :- |
| `requiresUserInteraction` prompt | Shows the tool name, the fact text on its own line and the tool description. Choices: Yes, No. No "don't ask again". The text cannot be edited. |
| Elicitation form | Shows our message, an editable text field with its description, and the choice field with our three values. Accept returns `{"action": "accept", "content": {...}}` with the edited values straight to the server. Decline returns `{"action": "decline"}`. |
| Claude's question dialog | Appears when asked for, with our four options, a "Type something" row and "Chat about this". Escape shows "Declined to answer". The answer goes to Claude, not to the plugin. |
| Silent save | Both `remember_plain` calls ran with no prompt, including the one without a hook `allow`. The session was in `auto` mode; the earlier refusal was in `default` mode. So the hook `allow` is needed in default mode and not in auto mode. |
| Compaction | SessionStart fired with `source: "compact"` and its context reached Claude again. PreCompact and PostCompact ran; nothing from them reached Claude. |
| Pasted text | The paste arrives inside `prompt`, wrapped in `<pasted_content id="...">` with the same id on the closing tag. Typed text sits outside the wrapper. |
| `CLAUDE_CODE_SESSION_ATTENDED` | `1` in the interactive session, `0` in the `claude -p` runs. |

**Decision that followed.** A doubtful fact is confirmed with an MCP elicitation form opened by `remember`: editable text and a lifetime choice. Accept saves the edited text, Decline means no and the fact is not offered again, Escape means later and the fact goes to the pending list. `/facts:review` uses the same form, so the hand-run fallback command is not needed for the MVP.

**Probe fault found.** The probe logged every `CLAUDE*` environment variable, which includes `CLAUDE_CODE_MESSAGING_TOKEN`, a session credential. The values pasted into the README were replaced with `[removed]` and the probe no longer logs that variable. The real plugin must never log the environment wholesale.

## Still unverified

- What Escape returns from the elicitation form in an interactive session. In `claude -p` the answer was `{"action": "cancel"}`; the design assumes the same.
- Whether a `/facts:review` flow of several forms in a row is pleasant to use.
- macOS; Python 3.9 running the hooks inside Claude Code (only compile and the validator were run on 3.9); hook latency.
