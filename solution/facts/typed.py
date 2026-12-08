"""What the person typed. One function, used by every hook.

A UserPromptSubmit `prompt` also carries text nobody typed: pasted blocks,
system and hook wrappers, and whole prompts made by Claude Code itself (a
finished background task, for one). Only typed text may back a quote, so when
unsure, the text was not typed.
"""
import re
import unicodedata

# <pasted_content id="832c"> ... </pasted_content id="832c">
_PASTE = re.compile(r"<pasted_content\b[^>]*>.*?</pasted_content\b[^>]*>", re.S)
# A paired block whose tag name has a dash or an underscore is a wrapper
# (<system-reminder>, <local-command-stdout>, <task-notification>), not HTML
# somebody typed.
_WRAPPER = re.compile(r"<([a-z][a-z0-9]*[-_][a-z0-9_-]*)\b[^>]*>.*?</\1\b[^>]*>", re.S)
_OPEN_WRAPPER = re.compile(r"<(?:pasted_content|[a-z][a-z0-9]*[-_][a-z0-9_-]*)\b[^>]*>")
_LEADING_TAG = re.compile(r"<[a-z][a-z0-9_-]*[\s>/]")

_QUOTES = {u"‘": "'", u"’": "'", u"‚": "'", u"′": "'",
           u"“": '"', u"”": '"', u"„": '"', u"″": '"', u"«": '"', u"»": '"'}
_QUOTE_TABLE = {ord(key): value for key, value in _QUOTES.items()}
_QUOTE_TABLE[0x60] = None  # backticks around a name are dropped: `api/` and api/ are the same words

LIMIT = 20000


def typed(payload):
    """The text the person typed in this prompt, or "" when there is none or it is unsure."""
    if not isinstance(payload, dict) or payload.get("agent_id"):
        return ""
    prompt = payload.get("prompt")
    if not isinstance(prompt, str):
        return ""
    text = _PASTE.sub("\n", prompt)
    text = _WRAPPER.sub("\n", text)
    # A wrapper that opens and never closes: nothing after it can be trusted.
    unclosed = _OPEN_WRAPPER.search(text)
    if unclosed:
        text = text[:unclosed.start()]
    text = text.strip()
    if _LEADING_TAG.match(text):
        return ""
    return text[:LIMIT]


def strings(value):
    """Every text in a JSON value, however deep."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for item in (value.values() if isinstance(value, dict) else value):
            for text in strings(item):
                yield text


def any_of(words):
    """A pattern for any of `words` as words of their own, in normalised text."""
    return re.compile(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(re.escape(word) for word in words))


def clip(text, limit):
    """A text on one line, cut to `limit` characters with a mark that it was."""
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + u"…"


def key(text):
    """The form two facts are compared in: normalised, without the final full stop."""
    return normalise(text).rstrip(".")


def inside(path):
    """Is this a path from the top of the project that cannot lead out of it, or be taken for an option?"""
    return bool(path) and not path.startswith(("/", "~", "-")) and ".." not in path.split("/")


def normalise(text):
    """The form two texts are compared in: NFC, straight quotes, no backticks, single spaces, no case."""
    text = unicodedata.normalize("NFC", text or "").translate(_QUOTE_TABLE)
    return " ".join(text.split()).casefold()
