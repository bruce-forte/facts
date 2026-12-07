"""What every strategy offers. A new kind of fact is a new subclass, and
neither the dispatcher nor the store changes."""


class Event(object):
    """One hook event, as a strategy sees it."""

    def __init__(self, name, project, typed="", tool=None, tool_input=None):
        self.name = name              # SessionStart, UserPromptSubmit or PreToolUse
        self.project = project
        self.typed = typed            # what the person typed, for UserPromptSubmit
        self.tool = tool
        self.tool_input = tool_input if isinstance(tool_input, dict) else {}


class Strategy(object):
    kinds = ()

    def admit(self, candidate, context):
        """A gate.Decision for a candidate fact: active, ask, pending, duplicate, amend or refuse."""
        raise NotImplementedError

    def match(self, event, facts):
        """The facts relevant to an event, best first."""
        return []

    def render(self, facts, budget):
        """The text to inject for at most `budget` facts."""
        return ""

    def enforce(self, event, facts):
        """The facts a tool call breaks, as [(fact, the entry that was hit)].

        What then happens (a reminder the first time, a deny from the second) is
        the same for every kind of fact and is decided in `blocking.decide`."""
        return []
