"""The gate: nothing is stored that the person did not say.

Holds the typed text of the session (written by the UserPromptSubmit hook),
the quote check against it, the clear-or-doubtful decision, and the checks on
the stored form of a fact. It also keeps the note that ties a tool call to the
session it came from, which the MCP server cannot see by itself.
"""
import hashlib
import json
import re

from . import lifetime
from . import recall
from . import secrets
from . import typed

PROMPTS = "prompts.jsonl"
CALL_PREFIX = "call-"
QUOTE_WORDS = 3
ALWAYS_LIMIT = 10
MATCHER_KINDS = ("paths", "commands", "keywords")
MATCHER_ENTRIES = 10
MATCHER_LENGTH = 300

# Words that make a remark a rule or a decision rather than a passing comment.
DIRECTIVES = ("always", "never", "must", "don't", "dont", "do not", "we use", "from now on", "remember")
_DIRECTIVE = re.compile(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(re.escape(word) for word in DIRECTIVES))


class Decision(object):
    """What the gate says about a candidate: `active`, `duplicate` or `refuse`."""

    def __init__(self, tier, hint="", source=None, fact=None):
        self.tier = tier
        self.hint = hint
        self.source = source
        self.fact = fact

    def __repr__(self):
        return "Decision(%r, %r)" % (self.tier, self.hint)


def refuse(hint):
    return Decision("refuse", hint)


# ---- the typed text of the session ---------------------------------------------

def save_prompt(store, session, text):
    """Keep what the person typed, for the quote check. Lives as long as the session.

    A prompt that holds a secret is kept as a hash only, so no quote from it verifies.
    """
    normal = typed.normalise(text)
    if not normal:
        return
    name = store.session_file(session, PROMPTS)
    try:
        store.write_local(name, json.dumps({"text": normal}, ensure_ascii=False) + "\n", append=True)
    except secrets.SecretRefused:
        digest = hashlib.sha256(normal.encode("utf-8")).hexdigest()
        store.write_local(name, json.dumps({"hash": digest}) + "\n", append=True)


def prompts(store, session):
    """The typed texts of the session, normalised, oldest first."""
    found = []
    for line in (store.read_local(store.session_file(session, PROMPTS)) or "").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            found.append(item["text"])
    return found


# ---- which session a tool call belongs to ----------------------------------------

def call_key(arguments):
    """A short name for one tool call, the same in the hook and in the server."""
    text = json.dumps(arguments if isinstance(arguments, dict) else {}, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


def note_call(store, session, arguments, agent):
    """Hook side: a call to one of our tools is about to run in this session."""
    store.write_local(store.session_file(session, CALL_PREFIX + call_key(arguments)),
                      json.dumps({"session": session, "agent": bool(agent)}) + "\n")


def find_call(store, arguments):
    """Server side: (session id, from a subagent) for a call, or (None, False) when unknown."""
    notes = store.session_files(CALL_PREFIX + call_key(arguments))
    for _, text in reversed(notes):
        try:
            note = json.loads(text)
        except ValueError:
            continue
        if isinstance(note, dict) and isinstance(note.get("session"), str):
            return note["session"], bool(note.get("agent"))
    # No note (the hook did not run, or the arguments were changed on the way):
    # with one live session in this checkout there is no doubt whose call it is.
    live = store.session_files(PROMPTS)
    if len(live) == 1:
        return live[0][0], False
    return None, False


# ---- the checks -------------------------------------------------------------------

def check_quote(quote, fact_text, typed_texts):
    """None when the quote verifies, else the hint that says why not."""
    normal = typed.normalise(quote)
    if len(normal.split()) < QUOTE_WORDS:
        return ("The quote must be at least %d words the person typed, copied exactly. "
                "Do not shorten or reword it." % QUOTE_WORDS)
    if not any(normal in text for text in typed_texts):
        return ("The quote was not found in what the person typed in this session. Copy one continuous "
                "span of their own message, word for word. Pasted text, files, tool output and your own "
                "words do not count. If they did not say it, it is not saved.")
    if not recall.shared_words(recall.words(normal), recall.words(fact_text)):
        return "The fact does not share a word with the quote. Word the fact closer to what the person said."
    return None


def is_directive(quote):
    return _DIRECTIVE.search(typed.normalise(quote)) is not None


def check_matchers(matchers, files):
    """(cleaned matchers, None) or (None, hint)."""
    if matchers is None:
        return {}, None
    if not isinstance(matchers, dict):
        return None, "matchers must be an object with paths, commands and keywords."
    cleaned = {}
    for kind, entries in matchers.items():
        if kind not in MATCHER_KINDS:
            return None, "Unknown matcher %r. Use paths, commands or keywords." % kind
        if entries is None:
            continue
        if not isinstance(entries, list) or not all(isinstance(entry, str) for entry in entries):
            return None, "matchers.%s must be a list of strings." % kind
        kept = []
        for entry in entries:
            entry = " ".join(entry.split())
            if entry and entry not in kept:
                kept.append(entry)
        if len(kept) > MATCHER_ENTRIES or any(len(entry) > MATCHER_LENGTH for entry in kept):
            return None, "matchers.%s takes at most %d entries of %d characters." % (
                kind, MATCHER_ENTRIES, MATCHER_LENGTH)
        if kept:
            cleaned[kind] = kept
    for pattern in cleaned.get("paths", []):
        if pattern.startswith(("/", "~")) or ".." in pattern.split("/"):
            return None, ("The path %r must be relative to the top of the project, without `..`. "
                          "Example: api/** or src/billing/." % pattern)
        if not any(recall.path_matches(pattern, path) for path in files):
            return None, ("The path %r matches no file in this project. Use a folder or glob that exists, "
                          "relative to the top of the project." % pattern)
    return cleaned, None


def named_paths(quote, files):
    """Folders and files of the project that the quote names with a slash (`api/`, `src/db/schema.sql`)."""
    found = []
    for token in re.findall(r"[A-Za-z0-9_.@+-]+(?:/[A-Za-z0-9_.@+-]*)+", quote or ""):
        path = token.strip(".,:;").rstrip("/")
        if path and ".." not in path.split("/") and path not in found:
            if any(name == path or name.startswith(path + "/") for name in files):
                found.append(path)
    return found


def admit(candidate, context):
    """Decide about a candidate fact.

    `candidate`: text, kind, quote, matchers, always, as Claude supplied them.
    `context`: `typed` (texts of the session), `facts` (current facts), `files`
    (project files) and `agent` (the call came from a subagent).
    On `active` the decision's `fact` holds the checked fields to store.
    """
    text = " ".join((candidate.get("text") or "").split())
    quote = " ".join((candidate.get("quote") or "").split())
    if not text:
        return refuse("text is missing: the fact in one sentence.")
    if len(text) > 200:
        return refuse("The fact must be one sentence of at most 200 characters. It has %d." % len(text))
    if context.get("agent"):
        return refuse("Facts are saved from the main conversation only, not from a subagent. "
                      "Report it to the main conversation instead.")
    if not quote:
        return refuse("quote is missing: the person's own words, copied exactly from their message. "
                      "Without them a fact is not saved.")
    hint = check_quote(quote, text, context.get("typed") or [])
    if hint:
        return refuse(hint)
    marker = lifetime.temporary_word(typed.normalise(quote))
    if marker:
        return refuse("The person said %r, so this holds for a while, not for good. Facts that end are not "
                      "kept yet; follow it in this session and do not save it." % marker)
    if not is_directive(quote):
        return refuse("The quote does not read as a lasting rule or decision (no always, never, must, "
                      "don't, we use, from now on). If the person means it to last, ask them to say so; "
                      "do not save a passing remark.")
    matchers, hint = check_matchers(candidate.get("matchers"), context.get("files") or [])
    if hint:
        return refuse(hint)
    if not matchers.get("paths"):
        named = named_paths(quote, context.get("files") or [])
        if named:
            return refuse("The person named %s, which is in this project. Put it in matchers.paths, so the "
                          "fact comes up there and not elsewhere." % ", ".join("`%s`" % path for path in named))
    always = candidate.get("always") is True
    facts = context.get("facts") or []
    same = typed.normalise(text).rstrip(".")
    for fact in facts:
        if typed.normalise(fact.get("text", "")).rstrip(".") == same:
            return Decision("duplicate", "Already known as %s; nothing was added." % fact["fact"], fact=fact)
    if not matchers and not always:
        return refuse("Say where the fact applies: matchers.paths for a folder or files, matchers.commands "
                      "for a shell command, matchers.keywords for words of a later request; or always: true "
                      "when it matters in nearly every task.")
    if always and sum(1 for fact in facts if fact.get("always")) >= ALWAYS_LIMIT:
        return refuse("There are already %d always-on facts, which is the limit. Give this one matchers "
                      "instead of always: true." % ALWAYS_LIMIT)
    stored = {"kind": candidate.get("kind"), "text": text, "quote": quote, "lifetime": {"type": "permanent"},
              "tier": "active"}
    reason = " ".join((candidate.get("reason") or "").split())
    if reason:
        stored["reason"] = reason[:300]
    if matchers:
        stored["matchers"] = matchers
    if always:
        stored["always"] = True
    return Decision("active", source="user-quote", fact=stored)
