"""The gate: nothing is stored that the person did not say.

Holds the typed text of the session (written by the UserPromptSubmit hook),
the quote check against it, the clear-or-doubtful decision, and the checks on
the stored form of a fact. It also keeps the note that ties a tool call to the
session it came from, which the MCP server cannot see by itself.
"""
import hashlib
import json
import os
import re

from . import anchors
from . import lessons
from . import lifetime
from . import recall
from . import secrets
from . import typed

PROMPTS = "prompts.jsonl"
CALL_PREFIX = "call-"
QUOTE_WORDS = 3
TEXT_LENGTH = 200
ALWAYS_LIMIT = 10
MATCHER_KINDS = ("paths", "commands", "keywords", "forbid", "forbid_commands")
# What a rule forbids, as against where it applies. Only these can count a violation or block.
FORBID_KINDS = ("forbid", "forbid_commands")
FORBID_TEXT_LENGTH = 3
MATCHER_ENTRIES = 10
MATCHER_LENGTH = 300
ALIKE_SHOWN = 3
SEPARATE = "none"

# Words that make a remark a rule or a decision rather than a passing comment.
# The weak ones are as common in a one-off request ("do not run it").
STRONG = ("always", "never", "must", "we use", "from now on", "remember")
WEAK = ("don't", "dont", "do not")
DIRECTIVES = STRONG + WEAK
# Softer wording: not enough to save without asking, enough to bring `remember` to mind.
SOFT = ("we should", "we prefer", "i prefer", "i'd prefer", "i would prefer", "i'd rather", "i would rather",
        "we usually", "we tend to", "we agreed", "we decided", "let's use", "lets use", "let's keep", "lets keep",
        "going forward", "make sure", "convention", "the rule is", "by default", "every time", "in this project",
        "in this repo", "should never", "should always", "should not", "shouldn't", "should stay", "should be kept",
        "would be nice", "would be nicer", "would be better", "is better", "are better", "we like", "i like",
        # A decision that changes an earlier one.
        "we moved to", "we switched to", "we migrated to", "we changed to", "we now use", "we no longer",
        "we dropped", "we stopped")


_DIRECTIVE = typed.any_of(DIRECTIVES)
_STRONG = typed.any_of(STRONG)
_NUDGE = typed.any_of(DIRECTIVES + SOFT)
# The person said why: the fact must carry it.
_REASON = typed.any_of(("because", "so that", "in order to", "otherwise"))
_ABBREVIATION = re.compile(r"(?<![a-z])(?:e\.g|i\.e|etc|vs|approx|incl|no)\.", re.I)
_SENTENCE_END = re.compile(r"[.!?][\"')\]]*\s+\S")


class Decision(object):
    """What the gate says about a candidate.

    `active`: save it now. `ask`: the person decides in the form. `pending`: keep it
    for review, with no form. `duplicate`: already known. `amend`: already known,
    and this call brings the reason it lacked. `alike`: not kept yet, because the
    facts in `alike` look like it and Claude has to say whether it replaces one.
    `refuse`: not kept, `hint` says why.
    """

    def __init__(self, tier, hint="", source=None, fact=None, reason=None, again=False, alike=None, cited=None):
        self.tier = tier
        self.hint = hint          # why it was refused; on `ask`, a line for the form
        self.source = source
        self.fact = fact
        self.reason = reason
        self.again = again        # a session-only remark the person made in an earlier session too
        self.alike = alike or []  # current facts that look like the candidate
        self.cited = cited or []  # the session's evidence a lesson stands on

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
    return [item["text"] for item in store.read_records(store.session_file(session, PROMPTS))
            if isinstance(item.get("text"), str)]


# ---- which session a tool call belongs to ----------------------------------------

def call_key(arguments):
    """A short name for one tool call, the same in the hook and in the server."""
    text = json.dumps(arguments if isinstance(arguments, dict) else {}, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


def note_call(store, session, arguments, agent, settings=None):
    """Hook side: a call to one of our tools is about to run in this session.

    The note also carries the plugin's settings, which only hooks are given.
    """
    note = {"session": session, "agent": bool(agent)}
    if settings:
        note["settings"] = settings
    store.write_local(store.session_file(session, CALL_PREFIX + call_key(arguments)), json.dumps(note) + "\n")


def _note(store, arguments):
    for _, text in reversed(store.session_files(CALL_PREFIX + call_key(arguments))):
        try:
            note = json.loads(text)
        except ValueError:
            continue
        if isinstance(note, dict) and isinstance(note.get("session"), str):
            return note
    return None


def find_call(store, arguments):
    """Server side: (session id, from a subagent) for a call, or (None, False) when unknown."""
    note = _note(store, arguments)
    if note is not None:
        return note["session"], bool(note.get("agent"))
    # No note (the hook did not run, or the arguments were changed on the way):
    # with one live session in this checkout there is no doubt whose call it is.
    live = store.session_files(PROMPTS)
    if len(live) == 1:
        return live[0][0], False
    return None, False


def call_settings(store, arguments):
    """Server side: the settings the hook saw for this call; empty when unknown."""
    note = _note(store, arguments)
    found = note.get("settings") if note else None
    return found if isinstance(found, dict) else {}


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


def nudge_word(text):
    """(word, strong) for wording in typed text that may state a lasting rule, else (None, False).

    Strong means a sentence that is not a question holds one of the STRONG words:
    only then is a turn that ends without a `remember` call worth one reminder.
    Text with a temporary marker ("for now") gives the marker, never strong: it
    may set how to work for a while, and is as often a one-off.
    """
    normal = typed.normalise(text)
    marker = lifetime.temporary_word(normal)
    if marker:
        return marker, False
    found = _NUDGE.search(normal)
    if not found:
        return None, False
    for sentence in re.findall(r"[^.!?\n]+[.!?]*", " ".join((text or "").split()).casefold()):
        strong = _STRONG.search(typed.normalise(sentence))
        if strong and not sentence.rstrip().endswith("?"):
            return strong.group(0), True
    return found.group(0), False


def one_sentence(text):
    """True when the text is one sentence: nothing follows its first full stop."""
    return _SENTENCE_END.search(_ABBREVIATION.sub("", text)) is None


def text_problem(text):
    """Why a sentence a person edited in a form cannot be a fact's text, in words for them; else None."""
    if len(text) > TEXT_LENGTH:
        return "the edited text has %d characters and %d is the most" % (len(text), TEXT_LENGTH)
    if not one_sentence(text):
        return "the edited text is more than one sentence"
    return None


def stated_reason(quote):
    """The word that opens a reason in the person's words ("because"), or None."""
    found = _REASON.search(typed.normalise(quote))
    return found.group(0) if found else None


def check_matchers(matchers, files):
    """(cleaned matchers, None) or (None, hint)."""
    if matchers is None:
        return {}, None
    if not isinstance(matchers, dict):
        return None, "matchers must be an object with paths, commands, keywords, forbid and forbid_commands."
    cleaned = {}
    for kind, entries in matchers.items():
        if kind not in MATCHER_KINDS:
            return None, "Unknown matcher %r. Use paths, commands, keywords, forbid or forbid_commands." % kind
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


def in_words(entry, text):
    """Does `entry` stand in `text` as words of its own? `npm` does not stand in "pnpm"."""
    entry = typed.normalise(entry)
    if not entry:
        return False
    return re.search(r"(?<![a-z0-9_-])%s(?![a-z0-9_-])" % re.escape(entry), typed.normalise(text)) is not None


def check_forbid(matchers, kind, quote):
    """None when what a fact forbids is in order, else the hint.

    A forbidden command or text can stop a tool call, so Claude may not choose
    it freely: every entry must stand in the person's own words, and a lesson,
    which is in Claude's words, forbids nothing.
    """
    entries = [(name, entry) for name in FORBID_KINDS for entry in matchers.get(name) or []]
    if not entries:
        return None
    if kind == "lesson" or not quote:
        return ("A lesson forbids nothing: only a rule in the person's own words can stop a call. Leave "
                "forbid and forbid_commands out; the lesson is still brought up.")
    for name, entry in entries:
        if name == "forbid" and len(entry) < FORBID_TEXT_LENGTH:
            return "matchers.forbid: %r is too short to look for. Give at least %d characters." % (
                entry, FORBID_TEXT_LENGTH)
        if not in_words(entry, quote):
            return ("matchers.%s: %r does not stand in the quote. What a rule forbids must be in the person's "
                    "own words, exactly as they typed it (they said \"never npm\": forbid_commands [\"npm\"]). "
                    "If they did not name it, leave it out: the rule is then brought up, and never blocks."
                    % (name, entry))
    return None


def named_paths(quote, files):
    """Folders and files of the project that the quote names with a slash (`api/`, `src/db/schema.sql`)."""
    found = []
    for token in re.findall(r"[A-Za-z0-9_.@+-]+(?:/[A-Za-z0-9_.@+-]*)+", quote or ""):
        path = token.strip(".,:;").rstrip("/")
        if path and ".." not in path.split("/") and path not in found:
            if any(name == path or name.startswith(path + "/") for name in files):
                found.append(path)
    return found


def _heads(fact_matchers):
    return [typed.normalise(entry).replace("*", " ").split()[:1] for entry in fact_matchers.get("commands") or []]


def _same_scope(one, other):
    """Which matcher two facts share: "commands", "paths", "keywords", or None."""
    heads = [head[0] for head in _heads(other) if head]
    if any(head and head[0] in heads for head in _heads(one)):
        return "commands"
    for mine in one.get("paths") or []:
        for theirs in other.get("paths") or []:
            if recall.path_matches(mine, theirs.rstrip("/")) or recall.path_matches(theirs, mine.rstrip("/")):
                return "paths"
    mine = [word for entry in one.get("keywords") or [] for word in recall.words(entry)]
    theirs = [word for entry in other.get("keywords") or [] for word in recall.words(entry)]
    if recall.shared_words(mine, theirs):
        return "keywords"
    return None


def _kin(one, other):
    """Looser than `recall.same_word`: `managed` and `management` are the same topic."""
    return recall.same_word(one, other) or len(os.path.commonprefix([one, other])) >= 5


def alike(text, matchers, always, facts):
    """The current facts that look like a candidate, closest first: same scope, similar words.

    Two facts about the same command, or with a shared keyword, look alike
    whatever their words ("We use bun." against a rule on `npm`). The same
    folder needs a shared content word as well, and so does an always-on fact,
    which overlaps every scope. Without a shared scope two words must be shared.
    A wrong hit costs Claude one more call; a miss leaves two lines that may
    contradict each other, so this errs towards hits.
    """
    mine = recall.words(text)
    found = []
    for fact in facts:
        theirs = recall.words(fact.get("text", ""))
        shared = len([word for word in mine if any(_kin(word, other) for other in theirs)])
        scope = _same_scope(matchers or {}, fact.get("matchers") or {})
        if scope is None and (always or fact.get("always")):
            scope = "always"
        if scope in ("commands", "keywords") or (scope and shared) or shared >= 2:
            found.append((shared, 1 if scope else 0, fact.get("ts", ""), fact))
    found.sort(key=lambda item: item[:3], reverse=True)
    return [item[3] for item in found]


def _cited(candidate, context, text):
    """(the evidence a candidate cites, None) or (None, hint). Only a lesson can cite evidence."""
    wanted = candidate.get("evidence")
    if wanted is None or wanted == []:
        return [], None
    if candidate.get("kind") != "lesson":
        return None, "evidence is for kind lesson only. Leave it out."
    if not isinstance(wanted, list) or not all(isinstance(key, str) for key in wanted) or len(wanted) > 10:
        return None, "evidence must be a list of the ids the plugin gave, such as [\"v-1a2b3c4d\"]."
    known = context.get("evidence") or {}
    cited = []
    for key in wanted:
        item = known.get(key.strip().strip("`"))
        if item is None:
            return None, ("No evidence %s was recorded in this session. The ids come from the plugin's note after "
                          "a check failed and then passed; never make one up. Without evidence, leave the field "
                          "out and the person is asked." % key[:40])
        if item not in cited:
            cited.append(item)
    for item in cited:
        if not lessons.names_command(text, item):
            return None, ("Name the command that works in the lesson: `%s`. A lesson says how the project "
                          "really works, for example: Tests are run with `make test`; `npm test` fails here."
                          % item["passed"])
    return cited, None


def admit(candidate, context):
    """Decide about a candidate fact.

    `candidate`: text, kind, quote, reason, lifetime, matchers, always, supersedes, evidence, anchors, as Claude
    supplied them.
    `context`: `typed` (texts of the session), `facts` (current facts), `files`
    (project files), `agent` (the call came from a subagent), `store` (to check a
    lifetime against the project; without it only its form is checked), `ended`
    (session-only facts of earlier sessions) and `evidence` (what `lessons.found` gives).
    A lesson needs no quote: with evidence that a check failed and then passed with no edit
    in between it is active, otherwise the person is asked. The decision's `cited` holds
    the evidence, which the caller writes to the log before the fact.
    On `active`, `ask` and `pending` the decision's `fact` holds the checked fields to store.

    `supersedes` is the id of the current fact this one replaces, or "none" when
    Claude was shown the look-alikes and says it is a separate fact. A replacement
    in the person's verified words is saved at once, directive word or not: it
    changes something that already was a fact.
    """
    text = " ".join((candidate.get("text") or "").split())
    quote = " ".join((candidate.get("quote") or "").split())
    if not text:
        return refuse("text is missing: the fact in one sentence.")
    if len(text) > TEXT_LENGTH:
        return refuse("The fact must be one sentence of at most %d characters. It has %d." % (TEXT_LENGTH, len(text)))
    if not one_sentence(text):
        return refuse("The fact must be one sentence. Save one fact per call; if the person stated two "
                      "rules, call remember once for each.")
    cited, hint = _cited(candidate, context, text)
    if hint:
        return refuse(hint)
    if not quote and candidate.get("kind") != "lesson":
        return refuse("quote is missing: the person's own words, copied exactly from their message. "
                      "Without them a fact is not saved.")
    if quote:
        hint = check_quote(quote, text, context.get("typed") or [])
        if hint:
            return refuse(hint)
    life, hint = lifetime.check(candidate.get("lifetime"), context.get("store"))
    if hint:
        return refuse(hint)
    # A temporary word in the person's own words: the fact cannot be saved for good unasked.
    marker = lifetime.temporary_word(typed.normalise(quote))
    condition = lifetime.condition_word(typed.normalise(quote))
    note = ""
    if marker and life["type"] == "permanent":
        if not condition:
            # "for now", with no stated end: it holds for this session.
            life = dict(lifetime.SESSION)
        elif candidate.get("lifetime") is None:
            return refuse("The person said %r, so this holds for a while. Say when it ends in `lifetime`: "
                          "until-branch-merged or until-branch-deleted (value: the branch), until-date (value: "
                          "YYYY-MM-DD), until-path-gone (value: the path), until-text-gone (value: the text), "
                          "ask (value: the condition in words) for anything else, or session when no end was "
                          "stated. If it is a lasting rule that only contains the word, pass {type: permanent} "
                          "and the person is asked." % condition)
        else:
            note = 'You said "%s", and it was proposed as lasting: choose under Holds.' % condition
    facts = context.get("facts") or []
    wanted = candidate.get("supersedes")
    if wanted is not None and not isinstance(wanted, str):
        return refuse('supersedes must be the id of the fact this one replaces, or "none".')
    wanted = (wanted or "").strip().strip("`")
    separate = wanted.lower() == SEPARATE
    old = None
    if wanted and not separate:
        old = next((fact for fact in facts if fact.get("fact") == wanted), None)
        if old is None:
            return refuse("No current fact has the id %s. `supersedes` takes the id of a fact that holds now "
                          '(`list` shows them), or "none" for a separate fact.' % wanted[:40])
    given = candidate.get("matchers")
    always = candidate.get("always") is True
    if cited and (given is None or isinstance(given, dict)):
        # A lesson applies to the commands of its evidence, whatever else Claude names.
        given = lessons.matchers_for(cited, given)
    if old is not None and not given and candidate.get("always") is None:
        # A replacement applies where the old fact did, unless Claude says otherwise.
        # What the old fact forbade is not inherited: the new words did not say it.
        given = dict((name, entries) for name, entries in (old.get("matchers") or {}).items()
                     if name not in FORBID_KINDS)
        always = old.get("always") is True
    matchers, hint = check_matchers(given, context.get("files") or [])
    if hint:
        return refuse(hint)
    hint = check_forbid(matchers, candidate.get("kind"), quote)
    if hint:
        return refuse(hint)
    for entry in matchers.get("forbid_commands") or []:
        # A forbidden command is also a place where the rule applies, so it is brought up there.
        if entry not in matchers.setdefault("commands", []) and len(matchers["commands"]) < MATCHER_ENTRIES:
            matchers["commands"].append(entry)
    if not matchers.get("paths"):
        named = named_paths(quote, context.get("files") or [])
        if named:
            return refuse("The person named %s, which is in this project. Put it in matchers.paths, so the "
                          "fact comes up there and not elsewhere." % ", ".join("`%s`" % path for path in named))
    anchored, hint = anchors.make(candidate.get("anchors"), matchers.get("paths"), context.get("store"))
    if hint:
        return refuse(hint)
    reason = " ".join((candidate.get("reason") or "").split())[:300]
    if not reason and stated_reason(quote):
        return refuse("The person said why (%r is in the quote). Pass that in `reason`, in their words."
                      % stated_reason(quote))
    same = typed.key(text)
    for fact in facts:
        if typed.key(fact.get("text", "")) == same:
            if reason and not fact.get("reason") and not context.get("agent"):
                return Decision("amend", fact=fact, reason=reason)
            return Decision("duplicate", "Already known as %s; nothing was added." % fact["fact"], fact=fact)
    if not matchers and not always:
        return refuse("Say where the fact applies: matchers.paths for a folder or files, matchers.commands "
                      "for a shell command, matchers.keywords for words of a later request; or always: true "
                      "when it matters in nearly every task.")
    if always and sum(1 for fact in facts if fact.get("always") and fact is not old) >= ALWAYS_LIMIT:
        return refuse("There are already %d always-on facts, which is the limit. Give this one matchers "
                      "instead of always: true." % ALWAYS_LIMIT)
    if old is None and not separate:
        found = alike(text, matchers, always, facts)
        if found:
            # Claude says which it is: a replacement, a separate fact, or the same thing again.
            return Decision("alike", alike=found[:ALIKE_SHOWN])
    stored = {"kind": candidate.get("kind"), "text": text, "lifetime": life, "tier": "active"}
    if quote:
        stored["quote"] = quote
    strong = bool(cited) and all(item.get("strong") for item in cited)
    source = "user-quote" if quote else "evidence" if cited else "inferred"
    if old is not None:
        stored["supersedes"] = old["fact"]
    if reason:
        stored["reason"] = reason
    if matchers:
        stored["matchers"] = matchers
    if always:
        stored["always"] = True
    if anchored:
        stored["anchors"] = anchored
    if context.get("agent"):
        # Nothing is saved on a subagent's word: the person looks at it first.
        return Decision("pending", source=source, fact=stored, cited=cited)
    if not quote:
        # A lesson in Claude's words. What the hooks saw happen stands in for the person's words;
        # when that is not sure enough, or there is none, the person decides.
        if strong:
            return Decision("active", source=source, fact=stored, cited=cited)
        return Decision("ask", source=source, fact=stored, cited=cited)
    if note:
        return Decision("ask", note, source="user-quote", fact=stored, cited=cited)
    if marker and life["type"] != "permanent":
        # They said how long it holds, and it ends by itself: kept without a form.
        again = life["type"] == "session" and any(
            typed.key(old.get(name, "")) == typed.key(stored[name])
            for old in context.get("ended") or [] for name in ("text", "quote"))
        return Decision("active", source="user-quote", fact=stored, again=again, cited=cited)
    if not is_directive(quote) and old is None and not strong:
        # They said it, but not as a rule (no always, never, must, ...): the person decides.
        return Decision("ask", source="user-quote", fact=stored, cited=cited)
    return Decision("active", source="user-quote", fact=stored, cited=cited)
