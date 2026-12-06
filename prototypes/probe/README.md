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
