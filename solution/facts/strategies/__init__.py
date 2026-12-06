"""One strategy per kind of fact. The dispatcher and the server know only this list."""
from .rules import RulesStrategy

ALL = [RulesStrategy()]


def for_kind(kind):
    """The strategy that handles a kind of fact, or None."""
    for strategy in ALL:
        if kind in strategy.kinds:
            return strategy
    return None
