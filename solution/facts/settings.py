"""The plugin's settings, as the person chose them when installing it.

Claude Code hands each `userConfig` option of plugin.json to hook processes as
`CLAUDE_PLUGIN_OPTION_<KEY>`. The MCP server does not get them, so the hook
passes them on in the note it leaves for each call (gate.note_call).
"""

# What happens when a clear rule comes with no reason:
#   save  keep it at once, without asking (the default)
#   ask   keep it at once; Claude asks the person why, once
#   form  open the form, which has a Why field, before it is kept
WHY = ("save", "ask", "form")
WHY_OPTION = "CLAUDE_PLUGIN_OPTION_WHY"


def why(value):
    """A valid `why` setting from whatever arrived; anything else is the default."""
    value = value.strip().lower() if isinstance(value, str) else ""
    return value if value in WHY else WHY[0]


def from_environ(environ):
    """The settings a hook sees, ready to go into a call note."""
    return {"why": why(environ.get(WHY_OPTION))}
