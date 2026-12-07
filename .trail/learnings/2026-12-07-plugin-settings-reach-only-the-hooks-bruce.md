---
title: "Plugin settings reach only the hooks, so the hook hands them to the memory server"
author: Bruce
date: 2026-12-07
branch: main
cost: { minutes: 22, tokens: 253790 }
id: l-053a299e
scope: repo
status: active
src: agent
touches:
  - solution/.claude-plugin/plugin.json
  - solution/facts/gate.py
  - solution/facts/server.py
  - docs/PLAYBOOK.md
---

## Decided
- The plugin has one setting, asked for at install: what to do when a clear rule comes with no reason. Default: save it without asking. Other values: Claude asks why once; or the form opens first so the person can fill in the why. The owner chose this on 2026-12-07 instead of one fixed behaviour.
- Claude Code gives a plugin's settings to hook processes only, not to the plugin's MCP server. The hook that already leaves a note for each tool call (to tell the server which session it is) now also writes the settings into that note.
- A remark that waits for the person's yes or no is kept only on this machine. It enters the shared log when accepted, as two events: the fact as pending, then the confirmation, so the log shows a person said yes.

## Tried and ruled out
- Passing the setting to the server through the server's own config file with the user_config placeholder: not tried, because nobody knows what the placeholder becomes when the plugin is loaded from a folder without being installed, and a server that fails to start breaks everything.
- A lifetime choice in the form before lifetimes exist: a "this session" fact would never end.

## Watch out
- Loaded from a folder (try-plugin), no settings dialog appears. A variable set in the shell that starts Claude Code does reach the hooks; the playbook tries the setting that way.
- A headless run cannot show a form; the answer is cancel and the remark goes to the waiting list. The form itself was not tried by a person yet, Escape included.
- Without a nudge on softer wording ("I think it would be nicer if") a small model never calls the save tool for a vague remark, so no form opens.

In the code:
- solution/facts/settings.py (CLAUDE_PLUGIN_OPTION_WHY), solution/.claude-plugin/plugin.json (userConfig.why)
- solution/facts/gate.py (note_call, call_settings, nudge_word, admit tiers ask/pending/amend)
- solution/facts/server.py (Wire.ask, _ask, _settle, review), solution/facts/pending.py
- docs/PLAYBOOK.md section M2
