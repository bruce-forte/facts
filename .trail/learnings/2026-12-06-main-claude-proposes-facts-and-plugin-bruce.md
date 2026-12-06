---
title: "Main Claude proposes facts and plugin code verifies them, no separate judge model"
author: Bruce
date: 2026-12-06
standing: true
id: l-a90f50eb
scope: repo
status: active
src: init-sessions
---

## Decided
- Main Claude has the full conversation context, while a small model sees only a snippet. A quote check against the user's words guards against hallucinated facts.
- In the code: Gate: main Claude proposes via the `remember` MCP tool. Plugin verifies the quote against logged prompts and sorts active/pending/discard by confidence. Do not delegate to Haiku in the MVP.

_From past Claude sessions here, Dec 5._
