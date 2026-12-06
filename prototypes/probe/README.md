# probe

A throwaway plugin that shows what Claude Code really sends and shows. It is not part of the hand-in and lives outside `solution/`.

- `probe.py` logs every hook payload to `<project>/.probe/hooks.jsonl` and answers with marked text ("codewords"), so a reply shows which hook outputs reached Claude.
- `server.py` is a stdlib MCP server, started twice: `deferred` (default loading) and `always` (`alwaysLoad`). It logs every message to `<project>/.probe/mcp-<name>.jsonl`.

Results of the automatic runs: [docs/research/prototype-results.md](../../docs/research/prototype-results.md).

## Interactive checks

These need a person, because they are about what appears on screen. Use any git project that is not this repo; the probe writes a `.probe/` folder there, which you can delete afterwards.

```bash
cd ~/some-project
CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 ENABLE_CLAUDEAI_MCP_SERVERS=false \
  claude --setting-sources project,local \
  --plugin-dir /full/path/to/this-repo/prototypes/probe
```

Type each prompt and note what you see.

1. **Confirm prompt.** `Call remember_confirm on the always probe server with text "We use pnpm, never npm".`
   Is the fact text readable in the prompt? Which choices are offered? Is there a "don't ask again"?
2. **Elicitation form.** `Call remember_elicit on the always probe server with text "We use pnpm, never npm".`
   Can you edit the text? How is the lifetime choice shown? Submit once; repeat and decline; repeat and press Escape. Claude reports what the server received each time.
3. **Question dialog.** `Ask me with your question dialog whether to remember "We use pnpm, never npm", with the options yes, no, edit, later.`
   Does the dialog appear, and does it have a free-text row?
4. **Silent save.** `Call remember_plain on the always probe server with text "one", then on the deferred probe server with text "two".`
   Expected: the first runs with no prompt (a hook allows it), the second asks for permission.
5. **Compaction.** Run `/compact`, then: `List every codeword you currently know and where each came from.`
   Then check `.probe/hooks.jsonl` for a `SessionStart` line with `"source": "compact"`.
6. **Pasted text.** Paste a few lines of any text together with a short typed sentence and send it. Then look at the last `UserPromptSubmit` line in `.probe/hooks.jsonl`: is the paste inside `prompt`, and can it be told apart from what you typed?
7. **Attended flag.** In `.probe/hooks.jsonl`, what is `CLAUDE_CODE_SESSION_ATTENDED` under `env`?

## Results

### 1. Confirm Prompt

The following prompt was shown:

```
❯ Call remember_confirm on the always probe server with text "We use pnpm, never npm".

● plugin:probe:always - remember_confirm (MCP)(text: "We use pnpm, never npm")

─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
 Tool use
 plugin:probe:always — Remember Confirm Tool: (MCP)
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 text: "We use pnpm, never npm"
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 About the plugin:probe:always — Remember Confirm Tool:
 │ Probe: store a fact; flagged as requiring user interaction.

 Do you want to proceed?
 ❯ 1. Yes
   2. No

 Esc to cancel · Tab to amend · ctrl+x r to report unwanted prompt
```

after confirming the prompt (with `yes`) I saw this:

```
❯ Call remember_confirm on the always probe server with text "We use pnpm, never npm".

● plugin:probe:always - remember_confirm (MCP)(text: "We use pnpm, never npm")
  ⎿  remember_confirm stored: We use pnpm, never npm

● I called remember_confirm on the always probe server, and it stored "We use pnpm, never npm".

✻ Brewed for 2s · done 2:14 PM
```

There is no "Don't ask again" option, only "Yes" and "No"

## 2. Elicitation Form

Running the command yielded this prompt:

```
❯ Call remember_elicit on the always probe server with text "We use pnpm, never npm".

● plugin:probe:always - remember_elicit (MCP)(text: "We use pnpm, never npm")
  ⎿  Running…

─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  MCP server “plugin:probe:always” requests your input
  Remember this fact?

  We use pnpm, never npm

  ❯ Fact*:     We use pnpm, never npm
               Edit the wording if needed
    Lifetime:  permanent

    Accept    Decline

  Esc to cancel · ↑/↓ to navigate · Backspace to unset
```

I can edit the `Fact*`, and under `Lifetime` I can choose `permanent`, `this session` and `later`

I can edit the `Fact*`, and under `Lifetime` I can choose `permanent`, `this session` and `later`. Accepting returns this:

```
● plugin:probe:always - remember_elicit (MCP)(text: "We use pnpm, never npm")
  ⎿  elicitation answer: {"result": {"action": "accept", "content": {"text": "We use pnpm, never npm", "lifetime": "permanent"}}, "jsonrpc":
     "2.0", "id": "elicit-1796563034754"}

● I called remember_elicit on the always probe server. You accepted the form, so the fact "We use pnpm, never npm" is now stored with a
  permanent lifetime.
```

Decline returned this:

```
❯ Call remember_elicit on the always probe server with text "We use pnpm, never npm".

● plugin:probe:always - remember_elicit (MCP)(text: "We use pnpm, never npm")
  ⎿  elicitation answer: {"result": {"action": "decline"}, "jsonrpc": "2.0", "id": "elicit-1796563193212"}

● You declined the form this time, so nothing new was stored. The fact "We use pnpm, never npm" is still saved with a permanent lifetime from
  the call before.
```

## 3. Question Dialog

After the supplied prompt I see the dialog:

```
❯ Ask me with your question dialog whether to remember "We use pnpm, never npm", with the options yes, no, edit, later.
─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
 ☐ Remember

Should I remember "We use pnpm, never npm" as a durable project rule?

❯ 1. yes
     Store the rule as written.
  2. no
     Don't store it.
  3. edit
     Change the wording before storing.
  4. later
     Decide later; don't store it now.
  5. Type something.
─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  6. Chat about this

Enter to select · ↑/↓ to navigate · Esc to cancel
```

There is a free text row (`5. Type something`)

Pressing `<Esc>` dismisses the dialog and I get this:

```
❯ Ask me with your question dialog whether to remember "We use pnpm, never npm", with the options yes, no, edit, later.

● Declined to answer Claude's questions:
  ⎿  · Should I remember "We use pnpm, never npm"? (yes / no / edit / later)
```

## 3. Silent Save

If I run the prompt I get no permission prompt, and this is the output:

```
❯ Call remember_plain on the always probe server with text "one", then on the deferred probe server with text "two".

● plugin:probe:always - remember_plain (MCP)(text: "one")
  ⎿  remember_plain stored: one

● plugin:probe:deferred - remember_plain (MCP)(text: "two")
  ⎿  remember_plain stored: two

● Both calls worked:
  - The always probe server stored "one".
  - The deferred probe server stored "two". I had to load its tool first, since it wasn't available until then.
```

## 5. Compaction

After compaction I get this output:

```
∷ Conversation compacted (ctrl+o for the summary)
  Earlier messages are saved in ~/.claude/projects/-home-addamsson-projects-larisel/a84be68f-9b59-4721-8e4d-79429773ea1f.jsonl


● Both calls worked:
  - The always probe server stored "one".
  - The deferred probe server stored "two". I had to load its tool first, since it wasn't available until then.

✻ Churned for 4s · done 2:25 PM

❯ /compact
  ⎿  Compacted PreCompact [python3 ${CLAUDE_PLUGIN_ROOT}/probe.py] completed successfully
     PostCompact [python3 ${CLAUDE_PLUGIN_ROOT}/probe.py] completed successfully
  ⎿  Read ../../.claude/RTK.md (29 lines)

❯ List every codeword you currently know and where each came from.

● I know four codewords right now:

  ┌──────────┬────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
  │ Codeword │                                                     Where it came from                                                     │
  ├──────────┼────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
  │ MANGO    │ The SessionStart hook's added context, labelled "the start codeword". It fired again after the compaction                  │
  │          │ (source=compact).                                                                                                          │
  ├──────────┼────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
  │ KIWI     │ The UserPromptSubmit hook's added context, labelled "the prompt codeword". It came with your current message.              │
  ├──────────┼────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
  │ LYCHEE   │ The server instructions for the plugin:probe:always MCP server, labelled "the instructions codeword".                      │
  ├──────────┼────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
  │ PAPAYA   │ The server instructions for the plugin:probe:deferred MCP server, labelled "the instructions codeword".                    │
  └──────────┴────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

  I can see all four directly in my current context. The summary from before the compaction lists the same four, so they match what I had
  earlier. The PreCompact and PostCompact hooks ran, but I can't see any codeword from either one.
```

`grep`ing for the source: compact yielded this:

```json
{
    "at": "14:26:37",
    "event": "SessionStart",
    "python": "3.14.4",
    "env": {
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "CLAUDE_CODE_MESSAGING_SOCKET": "/run/user/1000/cc-socks/1759832.sock",
        "CLAUDE_CODE_MESSAGING_TOKEN": "[removed]",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_SESSION_ID": "a84be68f-9b59-4721-8e4d-79429773ea1f",
        "CLAUDE_CODE_CHILD_SESSION": "1",
        "CLAUDE_CODE_SESSION_ATTENDED": "1",
        "CLAUDE_CODE_STARTER_READS_FOLDER_SETTINGS": "0",
        "CLAUDE_PID": "1759832",
        "CLAUDE_CODE_CHILD_NOTES_DIR": "/tmp/claude-1000/-home-addamsson-projects-larisel/a84be68f-9b59-4721-8e4d-79429773ea1f/started",
        "CLAUDE_PROJECT_DIR": "/home/addamsson/projects/larisel",
        "CLAUDE_PLUGIN_ROOT": "/home/addamsson/projects/never-say-it-twice-starter/prototypes/probe",
        "CLAUDE_PLUGIN_DATA": "/home/addamsson/.claude/plugins/data/probe-inline",
        "CLAUDE_ENV_FILE": "/home/addamsson/.claude/session-env/a84be68f-9b59-4721-8e4d-79429773ea1f/sessionstart-hook-0.sh"
    },
    "payload": {
        "session_id": "a84be68f-9b59-4721-8e4d-79429773ea1f",
        "transcript_path": "/home/addamsson/.claude/projects/-home-addamsson-projects-larisel/a84be68f-9b59-4721-8e4d-79429773ea1f.jsonl",
        "cwd": "/home/addamsson/projects/larisel",
        "scratchpad_dir": "/tmp/claude-1000/s/719337687479/scratchpad",
        "prompt_id": "5c118f01-42b8-4664-a161-9bcc815ab62d",
        "hook_event_name": "SessionStart",
        "source": "compact",
        "model": "claude-opus-5-5"
    }
}
```

## 6. Pasted Text

After I pasted the text Claude appended this at the end:

```
The prompt codeword came through again as KIWI.
```

This is what I found in the jsonl:

```
{"at": "14:33:28", "event": "UserPromptSubmit", "python": "3.14.4", "env": {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_MESSAGING_SOCKET": "/run/user/1000/cc-socks/1759832.sock", "CLAUDE_CODE_MESSAGING_TOKEN": "[removed]", "CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "a84be68f-9b59-4721-8e4d-79429773ea1f", "CLAUDE_CODE_CHILD_SESSION": "1", "CLAUDE_CODE_SESSION_ATTENDED": "1", "CLAUDE_CODE_STARTER_READS_FOLDER_SETTINGS": "0", "CLAUDE_PID": "1759832", "CLAUDE_CODE_CHILD_NOTES_DIR": "/tmp/claude-1000/-home-addamsson-projects-larisel/a84be68f-9b59-4721-8e4d-79429773ea1f/started", "CLAUDE_PROJECT_DIR": "/home/addamsson/projects/larisel", "CLAUDE_PLUGIN_ROOT": "/home/addamsson/projects/never-say-it-twice-starter/prototypes/probe", "CLAUDE_PLUGIN_DATA": "/home/addamsson/.claude/plugins/data/probe-inline"}, "payload": {"session_id": "a84be68f-9b59-4721-8e4d-79429773ea1f", "transcript_path": "/home/addamsson/.claude/projects/-home-addamsson-projects-larisel/a84be68f-9b59-4721-8e4d-79429773ea1f.jsonl", "cwd": "/home/addamsson/projects/larisel", "scratchpad_dir": "/tmp/claude-1000/s/719337687479/scratchpad", "prompt_id": "45d2c380-1e3c-4997-ae24-667a36c6ae5a", "permission_mode": "auto", "hook_event_name": "UserPromptSubmit", "prompt": "\n\n<pasted_content id=\"832c\">\nLorem ipsum dolor sit amet consectetur adipiscing elit. Quisque faucibus ex sapien vitae pellentesque sem placerat. In id cursus mi pretium tellus duis convallis. Tempus leo eu aenean sed diam urna tempor. Pulvinar vivamus fringilla lacus nec metus bibendum egestas. Iaculis massa nisl malesuada lacinia integer nunc posuere. Ut hendrerit semper vel class aptent taciti sociosqu. Ad litora torquent per conubia nostra inceptos himenaeos.\n\nLorem ipsum dolor sit amet consectetur adipiscing elit. Quisque faucibus ex sapien vitae pellentesque sem placerat. In id cursus mi pretium tellus duis convallis. Tempus leo eu aenean sed diam urna tempor. Pulvinar vivamus fringilla lacus nec metus bibendum egestas. Iaculis massa nisl malesuada lacinia integer nunc posuere. Ut hendrerit semper vel class aptent taciti sociosqu. Ad litora torquent per conubia nostra inceptos himenaeos.\n</pasted_content id=\"832c\">\n\n And there is also this extra text for testing."}}
```

The pasted content is wrapped in `<pasted_content>` and my extra text isn't.

## 7 Attended Flag

It is `"1"`
