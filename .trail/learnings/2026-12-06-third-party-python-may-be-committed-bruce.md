---
title: Third-party Python may be committed into the plugin only when it has no compiled code
author: Bruce
date: 2026-12-06
branch: main
cost: { minutes: 1, tokens: 1743 }
id: l-5e4173c9
scope: repo
status: active
src: agent
---

## Decided
- The plugin may carry third-party packages committed into its own folder, so users download nothing. Only pure-Python packages qualify, because a compiled binary is tied to one Python version, system and processor.
- The event log format is written as one JSON Schema file and checked at runtime by a vendored fastjsonschema. Reason: one source of truth for the format, with no install step.
- A hook must approve the plugin's own MCP tools. Reason: in default permission mode an unapproved MCP tool stops at a permission prompt, so "save silently" does not work without it.

## Tried and ruled out
- The standard jsonschema package: its dependency rpds is a compiled binary, so it cannot be vendored.
- fastjsonschema 2.22.3: fails on Python 3.9 with a TypeError on `str | None`. The macOS Command Line Tools ship Python 3.9, so that version is out.

## Watch out
- UserPromptSubmit also fires for text nobody typed, such as a subagent's task notification. Anything that treats the prompt as the user's words must filter those first.
- Claude Code sends `server/discover` before `initialize`; an MCP server must answer unknown methods with an error instead of crashing.

In the code:
- Pin `fastjsonschema==2.21.2` (2.21.1 and 2.20.0 also ran on Python 3.9.25).
- Vendor with `uv pip install --target <folder> <package>` and put the folder on `sys.path`.
- Hook answer that approves the tool: PreToolUse with `permissionDecision: "allow"`, see prototypes/probe/probe.py.
- Results: docs/research/prototype-results.md
