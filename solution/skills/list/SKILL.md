---
name: list
description: Show the facts the plugin holds for this project - each with who said it, when, why and its id. A word after it narrows the list ("/facts:list tests"); "history" shows what was replaced or ended.
argument-hint: "[topic | history]"
disable-model-invocation: true
---

The person typed after the command: "$ARGUMENTS"

Call the `list` tool of the facts plugin (`mcp__plugin_facts_facts__list`) once:

- nothing typed after the command: no arguments;
- the one word `history`: `history: true`;
- anything else: `about` set to those words, as they are.

Show the tool's result to the person as it is, every line, with the id at the end of each line (`f-…`): they need it for `allow f-…` and `block f-…`. Add nothing, leave nothing out, and do not call any other tool.
