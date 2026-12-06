"""Decisions, rules and lessons: one-sentence facts with matchers."""
from .. import gate
from .. import recall
from .. import render
from .base import Strategy


class RulesStrategy(Strategy):
    kinds = ("decision", "rule", "lesson")

    def admit(self, candidate, context):
        return gate.admit(candidate, context)

    def match(self, event, facts):
        if event.name == "SessionStart":
            return sorted((fact for fact in facts if fact.get("always")), key=lambda fact: fact.get("ts", ""))
        if event.name == "UserPromptSubmit":
            if not event.typed:
                return []
            return recall.rank((recall.score_prompt(fact, event.typed, event.project), fact) for fact in facts)
        if event.name == "PreToolUse":
            return recall.rank((recall.score_tool(fact, event.tool, event.tool_input, event.project), fact)
                               for fact in facts)
        return []

    def render(self, facts, budget):
        return "\n".join(render.fact_line(fact) for fact in facts[:budget])

    def enforce(self, event, facts):
        return None  # reminders only, until rules can block
