---
name: review
description: Go through the remarks the facts plugin kept for later. One form per remark - accept, decline, or leave it.
disable-model-invocation: true
---

Call the `review` tool of the facts plugin (`mcp__plugin_facts_facts__review`) once, with no arguments.

The tool opens one form for each waiting remark and the person answers there. Do not ask them about the remarks yourself, and do not call `remember` for any of them.

When the tool returns, show its result to the person as it is.
