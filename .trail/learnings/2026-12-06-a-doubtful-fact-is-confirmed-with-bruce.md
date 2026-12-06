---
title: "A doubtful fact is confirmed with a form the plugin's own server opens, not by Claude asking"
author: Bruce
date: 2026-12-06
branch: main
cost: { minutes: 8, tokens: 32394 }
id: l-18ed25de
scope: repo
status: active
src: agent
touches:
  - prototypes/probe/server.py
  - prototypes/probe/probe.py
  - docs/research/prototype-results.md
---

## Decided
- When the plugin is unsure a remark is a lasting fact, its MCP server opens an elicitation form itself (see `elicit` in prototypes/probe/server.py): editable fact text plus a lifetime choice. Reason: the answer goes straight to the server, so the code has proof the person answered, and the person can fix the wording.
- Accept saves the text as edited. Decline means no, and the fact is not offered again. Escape means later, and the fact waits in the pending list.
- The review command reuses the same form, so no separate hand-run tool is needed for the first version.

## Tried and ruled out
- Claude's own question dialog: it has a free-text row and "Chat about this", but the answer goes to Claude, which would then have to report it truthfully, and Claude may skip asking.
- The yes/no confirm prompt from the `requiresUserInteraction` flag: readable, but the text cannot be edited and there is no "later".

## Watch out
- Escape on the form was not tried by a person. In a non-interactive run the server received `{"action": "cancel"}`; the design assumes the same.
- A session in auto permission mode ran the plugin's tools with no prompt; in default mode they stop at a permission prompt unless a PreToolUse hook answers `allow`.
- Never log the environment wholesale from a hook: `CLAUDE_CODE_MESSAGING_TOKEN` is in it. The probe did and the value ended up pasted into a document.
- Pasted text arrives in the UserPromptSubmit `prompt` wrapped in `<pasted_content id="...">`; only text outside it was typed.

In the code:
- Form request: JSON-RPC method `elicitation/create` with `requestedSchema`; answers `accept` (with `content`), `decline`, `cancel`.
- `CLAUDE_CODE_SESSION_ATTENDED` is `1` when a person is present, `0` under `claude -p`.
- Results: docs/research/prototype-results.md
