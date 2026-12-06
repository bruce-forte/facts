"""How long a fact holds. In M1: only the words that say "this is temporary".

A remark with such a word must not become a lasting fact. Facts that end by
themselves come with milestone M3; until then the gate refuses them.
"""
import re

TEMPORARY = ("today", "tonight", "tomorrow", "for now", "for the moment", "for the time being", "right now",
             "this week", "this sprint", "this session", "temporarily", "temporary", "until", "till",
             "waiting on", "waiting for", "while we", "in the meantime", "meanwhile", "just this once",
             "this time", "for this task", "for this pr")
_TEMPORARY = re.compile(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(re.escape(word) for word in TEMPORARY))


def temporary_word(normalised_text):
    """The first temporary marker in a normalised text, or None."""
    found = _TEMPORARY.search(normalised_text)
    return found.group(0) if found else None
