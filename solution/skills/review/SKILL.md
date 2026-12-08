---
name: review
description: Go through what the facts plugin kept for you - facts whose code is gone (update, retire, keep) and remarks kept for later (accept, decline, leave). One form each.
disable-model-invocation: true
---

Call the `review` tool of the facts plugin (`mcp__plugin_facts_facts__review`) once, with no arguments.

The tool opens one form for each fact that may be out of date and for each waiting remark, and the person answers there. Do not ask them about these yourself, and do not call `remember` or `forget` for any of them.

When the tool returns, show its result to the person as it is.
