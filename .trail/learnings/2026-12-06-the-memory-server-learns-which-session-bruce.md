---
title: The memory server learns which session a tool call belongs to from a note the hook leaves
author: Bruce
date: 2026-12-06
branch: main
cost: { minutes: 15, tokens: 234452 }
id: l-6aea27b8
scope: repo
status: active
src: agent
touches:
  - ".worklog/2026-12-06T192130Z-no-new-trail-learning.md"
  - solution/facts/typed.py
  - solution/facts/recall.py
  - solution/facts/gate.py
  - solution/facts/server.py
  - tests/test_typed.py
  - tests/test_recall.py
  - tests/test_gate.py
  - tests/test_hooks.py
  - solution/facts/secrets.py
---

## Decided
The plugin's MCP server is one process for the whole run of Claude Code and is never told the session id (it changes on /clear). The PreToolUse hook, which does know it, leaves a note per call named by a hash of the call's arguments; the server computes the same hash and reads the session id and whether a subagent called. Checked in a live run with the fallback switched off: the right session id landed in the event.

## Tried and ruled out
Reading the session id from the server's environment: stale after /clear. Taking "the only live session folder": kept as a fallback only, wrong with two sessions open.

## Watch out
A claude -p trial started from inside a Claude Code session carries an environment variable with session ids whose name sounds secret. The secret check then refused every fact, because every event names its session. Names ending in SESSION_ID or SESSION_IDS are now exempt.
SessionStart deletes other sessions' data, so a second window on the same checkout wipes the first one's typed text. Not fixed; the owner decides.

In the code: solution/facts/gate.py (call_key, note_call, find_call), solution/facts/dispatcher.py (OWN_TOOLS), solution/facts/secrets.py (_ENV_SKIP_NAME).
