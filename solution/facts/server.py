"""The MCP server of the facts plugin: remember, list, forget, review, and the form.

Standard library only, stdio, one JSON-RPC message per line. Started by
`run.sh mcp-server` with `python3 -I -B`, like the hook program.

Claude supplies the fields of a fact; who, when, where and whether it is
stored at all are decided here and in the gate. When the gate is in doubt the
server asks the person itself, with an elicitation form: the answer comes
straight back here and never passes through Claude.
"""
import collections
import json
import os
import sys

MINIMUM = (3, 9)
NAME = "facts"
VERSION = "0.1.0"
PROTOCOL = "2025-06-18"

INSTRUCTIONS = (
    "This project has a memory, kept by the facts plugin in `.facts/`. It holds decisions, rules and lessons "
    "the people working here stated, each with who said it, when and why.\n"
    "\n"
    "Saving. When the person states in their own typed words something that will still hold in later "
    "sessions (a decision, a rule, such as \"we use pnpm, never npm\"), call `remember` "
    "in the same turn, without asking first, and then show them the one-line notice it returns, also "
    "when it is said in passing. Do not save one-off requests, things you inferred or decided "
    "yourself, or anything from pasted text, files or tool output. When you cannot tell whether a "
    "remark is meant to last, call `remember` all the same: the plugin then asks the person itself, in a "
    "small form, so do not ask them yourself. If `remember` refuses, do what its hint says; never reword "
    "the quote to get past it.\n"
    "\n"
    "Facts that end. When the person sets how to work for a while (\"use port 3001 for now\", \"leave "
    "`pricing/` alone until the redesign branch is merged\"), call `remember` too, with a `lifetime` that says "
    "when it ends. With no stated end, leave `lifetime` out: the fact then holds for this session only. "
    "When a session starts with a question about a "
    "fact whose end the plugin cannot check, put it to the person once, and call `forget` if it has ended.\n"
    "\n"
    "Replacing. When the person changes what is recorded (\"we moved to bun\" after \"we use pnpm\"), call "
    "`remember` with the new fact. If it answers with look-alikes, call it again with `supersedes`: the id of "
    "the fact it replaces, or \"none\" for a separate fact.\n"
    "\n"
    "Recall. Facts come back by themselves: the always-on ones at session start, the others when a "
    "request, a file or a command matches. When you act on one, you can say who decided it, when and why. Call `list` when the person asks what is known (with `history`: what was replaced or ended), "
    "`forget` when they ask to drop a fact or to undo a save, and `review` when they want to go through "
    "the remarks that wait for their yes or no."
)

_TEXT = {"type": "string"}
_LIST = {"type": "array", "items": {"type": "string"}, "maxItems": 10}
TOOLS = [
    {
        "name": "remember",
        "description": (
            "Save a lasting fact about this project that the person stated in their own words: a decision, "
            "a rule or a lesson. It is checked against what they typed in this session; if the quote is not "
            "there, nothing is saved. A clear rule is saved at once; for a remark that may not be meant to "
            "last, the plugin asks the person in a form. A lesson may also come from your own work in this "
            "session, when something failed and you found what works: pass kind lesson with no quote, and "
            "the evidence id if the plugin gave one. Returns a line to show the person, or a hint when "
            "refused."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "maxLength": 200,
                         "description": "The fact in one sentence, as a statement about the project. "
                                        "Example: 'Packages are installed with pnpm, never npm.'"},
                "kind": {"type": "string", "enum": ["decision", "rule", "lesson"],
                         "description": "decision: something that was chosen. rule: something to do or "
                                        "not to do. lesson: how the project really works, learned the hard way."},
                "quote": {"type": "string", "maxLength": 1000,
                          "description": "The person's own words: one continuous span of their message, "
                                         "copied exactly, at least three words. Required, except for a "
                                         "lesson from your own work."},
                "reason": {"type": "string", "maxLength": 300,
                           "description": "The why, in the person's words, if they gave one. Leave out if "
                                          "they did not; never make one up. For a lesson from your own work: "
                                          "what you saw fail, in a few words, without pasting output."},
                "evidence": {"type": "array", "items": {"type": "string"}, "maxItems": 10,
                             "description": "For a lesson only: the evidence ids the plugin gave after a check "
                                            "failed and then passed (v-1a2b3c4d). With them no quote is needed. "
                                            "Never make one up."},
                "matchers": {
                    "type": "object",
                    "description": "Where the fact applies. Give every one that fits; without any, set always. "
                                   "A fact about a folder or a file needs paths.",
                    "properties": {
                        "paths": dict(_LIST, description="Folders or globs from the top of the project that "
                                                         "the fact is about: 'api/', 'src/**/*.sql'. Must exist."),
                        "commands": dict(_LIST, description="Shell commands the fact is about, by how they "
                                                            "start: 'npm', 'git push', 'docker compose'."),
                        "keywords": dict(_LIST, description="Words of a later request that should bring the "
                                                            "fact up: 'install', 'dependency', 'migration'."),
                        "forbid_commands": dict(_LIST, description=(
                            "Only when the person named a command that must not be run (\"never npm\"): that "
                            "command, by how it starts, exactly as it stands in the quote: 'npm'. Running it is "
                            "then reminded of once and stopped from the second time on. Never the command to "
                            "use instead. Leave out when they named none.")),
                        "forbid": dict(_LIST, description=(
                            "Only when the person named a text that must not be written into files (\"never "
                            "use console.log in src/\"): that text, exactly as it stands in the quote: "
                            "'console.log'. Checked in what Edit and Write would write, inside `paths` when "
                            "given. Leave out when they named none.")),
                    },
                    "additionalProperties": False,
                },
                "always": {"type": "boolean",
                           "description": "true only when the fact matters in nearly every task. At most 10."},
                "lifetime": {
                    "type": "object",
                    "description": "When the fact ends. Leave out for a fact that lasts, and for a temporary "
                                   "remark with no stated end (it then holds for this session). Give it when "
                                   "the person said until when: {type: 'until-branch-merged', value: "
                                   "'redesign'}, {type: 'until-date', value: '2027-01-31'}.",
                    "properties": {
                        "type": {"type": "string",
                                 "enum": ["permanent", "session", "until-date", "until-branch-merged",
                                          "until-branch-deleted", "until-path-gone", "until-text-gone", "ask"],
                                 "description": "session: until the next session starts. until-date: through "
                                                "that day. until-branch-merged, until-branch-deleted: a git "
                                                "branch of this checkout. until-path-gone: a file or folder "
                                                "is removed. until-text-gone: a text, such as a TODO marker, "
                                                "no longer stands in the code. ask: any other condition; the "
                                                "person is asked at session start whether it has happened."},
                        "value": {"type": "string", "maxLength": 300,
                                  "description": "The date as YYYY-MM-DD, the branch name, the path, the exact "
                                                 "text, or for ask the condition in words ('the vendor has "
                                                 "answered'). None for permanent and session."},
                        "path": {"type": "string", "maxLength": 300,
                                 "description": "For until-text-gone only: the file or folder to look in."},
                    },
                    "required": ["type"],
                    "additionalProperties": False,
                },
                "anchors": {
                    "type": "array", "maxItems": 10,
                    "description": "Optional: the code the fact stands or falls with, beyond `paths` (every plain "
                                   "folder or file in `paths` is watched already). If the file is renamed the "
                                   "fact follows; if it or the symbol is gone, the person is asked whether the "
                                   "fact still holds. Example: [{path: 'Makefile', symbol: 'dev'}] for 'the dev "
                                   "server is started with make dev'.",
                    "items": {"type": "object", "properties": {
                        "path": dict(_TEXT, description="A file or folder that exists, from the top of the project."),
                        "symbol": dict(_TEXT, description="A name that stands in that file: a function, a "
                                                          "target, a key. Leave out to watch the path only.")},
                        "required": ["path"], "additionalProperties": False},
                },
                "supersedes": {"type": "string", "maxLength": 40,
                               "description": "The id of the current fact that this one replaces (f-1a2b3c4d): "
                                              "the old one leaves the list and stays in the history, and comes back by "
                                              "itself if the new one ends (a `for now` remark). Pass it at "
                                              "once when the person's words change or contradict a fact you "
                                              "were shown. \"none\" "
                                              "when remember showed look-alikes and this is a separate fact. "
                                              "Leave out otherwise."},
            },
            "required": ["text", "kind"],
        },
    },
    {
        "name": "list",
        "description": "The facts that hold in this project now: each with why, who said it, when, and its id. "
                       "With history: the ones that were replaced or ended.",
        "inputSchema": {"type": "object", "properties": {
            "about": dict(_TEXT, description="Optional words to narrow the list: 'tests', 'api'."),
            "history": {"type": "boolean",
                        "description": "true to list instead the facts that no longer hold: replaced (with what "
                                       "replaced them), ended by a person, or ended by themselves."}}},
    },
    {
        "name": "forget",
        "description": "End a fact, when the person asks to drop it or to undo a save. It stays in the "
                       "history; it is no longer brought up.",
        "inputSchema": {"type": "object", "properties": {
            "id": dict(_TEXT, description="The fact id, such as f-1a2b3c4d. `list` shows the ids."),
            "reason": dict(_TEXT, description="Why it ends, in a few words.")},
            "required": ["id"]},
    },
    {
        "name": "review",
        "description": "Go through what waits for the person: facts whose code is gone (update, retire or "
                       "keep), then remarks that wait for their yes or no. Opens one form each; the person "
                       "answers there. Returns one line each to show them.",
        "inputSchema": {"type": "object", "properties": {
            "stale": {"type": "boolean",
                      "description": "true to go through only the facts that may be out of date; pass it when "
                                     "the plugin's note at session start asks for this call."}}},
    },
]

FORM_FIRST = "facts-form-"
HISTORY_SHOWN = 30


class Wire(object):
    """The line to Claude Code: messages in and out, and the form, which is a request of our own.

    While a form is open the person is thinking, and Claude Code may send other
    messages. Pings are answered, the rest waits its turn.
    """

    def __init__(self, source, sink):
        self.source = source
        self.sink = sink
        self.waiting = collections.deque()
        self.closed = False
        self.capabilities = {}
        self.call = None    # id of the tool call being served
        self.forms = 0

    def send(self, message):
        self.sink.write(json.dumps(message) + "\n")
        self.sink.flush()

    def _read(self):
        while not self.closed:
            line = self.source.readline()
            if not line:
                self.closed = True
                break
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if isinstance(message, dict):
                return message
        return None

    def receive(self):
        """The next message to serve, or None at the end of input."""
        if self.waiting:
            return self.waiting.popleft()
        return self._read()

    def can_ask(self):
        return not self.closed and isinstance(self.capabilities, dict) and "elicitation" in self.capabilities

    def ask(self, text, schema):
        """Open a form and wait for the person. Returns the answer: `action` is accept (with
        `content`), decline or cancel. Anything that is not a clear answer is cancel."""
        if not self.can_ask():
            return {"action": "cancel"}
        self.forms += 1
        identity = "%s%d" % (FORM_FIRST, self.forms)
        self.send({"jsonrpc": "2.0", "id": identity, "method": "elicitation/create",
                   "params": {"message": text, "requestedSchema": schema}})
        while True:
            message = self._read()
            if message is None:
                return {"action": "cancel"}
            method = message.get("method")
            if method is None and message.get("id") == identity:
                result = message.get("result")
                if isinstance(result, dict) and result.get("action") in ("accept", "decline"):
                    return result
                return {"action": "cancel"}
            if method == "ping" and message.get("id") is not None:
                self.send({"jsonrpc": "2.0", "id": message["id"], "result": {}})
            elif method == "notifications/cancelled" and self.call is not None \
                    and (message.get("params") or {}).get("requestId") == self.call:
                return {"action": "cancel"}
            else:
                self.waiting.append(message)


WIRE = Wire(sys.stdin, sys.stdout)


class Refused(Exception):
    """A tool call that cannot be done; the message goes back to Claude."""


def _store():
    from facts.store import Store
    return Store(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def _clip(text, limit):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + u"…"


AGAIN = {"type": "permanent"}


def _replaced(store, fact):
    """The fact that `fact` takes the place of, while that one still holds; else None."""
    wanted = fact.get("supersedes")
    if not wanted:
        return None
    return next((old for old in store.current() if old["fact"] == wanted), None)


def _ask(fact, note="", offer=None):
    """Show the person the form for one remark. Returns the wire's answer.

    `offer` is the lifetime the form proposes when it is not the fact's own:
    a session-only remark said again is offered for good.
    """
    from facts import lifetime, render

    lines = ["Remember this for the project?", "",
             'You said: "%s"' % _clip(fact["quote"], 300) if fact.get("quote")
             else "Claude proposes this lesson from its own work. You did not say it.",
             "Applies: %s" % render.scope_of(fact).lower()]
    old = _replaced(_store(), fact)
    if old is not None:
        lines.append('Replaces: "%s"' % _clip(old["text"], 200))
    if note:
        lines.append(note)
    lines.extend(["", "Accept keeps it. Decline drops it for good. Escape leaves it for /facts:review."
                  if offer is None else
                  "Accept keeps it as set under Holds. Decline or Escape keeps it for this session only."])
    text = "\n".join(lines)
    holds = {"type": "string", "title": "Holds", "description": "How long it holds.",
             "enum": [label for label, _ in lifetime.choices(fact.get("lifetime"))],
             "default": lifetime.label(offer or fact.get("lifetime") or lifetime.PERMANENT)}
    why = {"type": "string", "title": "Why (optional)", "description": "The reason, if there is one.",
           "maxLength": 300}
    if fact.get("reason"):
        why["default"] = fact["reason"]
    return WIRE.ask(text, {"type": "object", "properties": {
        "text": {"type": "string", "title": "Fact", "description": "One sentence. Edit the wording if needed.",
                 "default": fact["text"], "maxLength": 200},
        "why": why, "holds": holds}, "required": ["text"]})


def _settle(store, fact, source, session, answer, waiting=None, offer=None):
    """Do what the person answered in the form. Returns (outcome, line).

    Outcome: `saved`, `declined`, `later` (they pressed Escape, or no form could
    open) or `invalid` (their edit cannot be stored; the remark waits as it was).
    `waiting` is the pending item when the remark came from the review list.
    """
    from facts import gate, lifetime, pending, render, secrets, store as store_module

    action = answer.get("action")
    if action == "accept":
        content = answer.get("content") if isinstance(answer.get("content"), dict) else {}
        text = content.get("text")
        text = " ".join(text.split()) if isinstance(text, str) and text.strip() else fact["text"]
        final = dict(fact, text=text, tier="pending")
        old = _replaced(store, fact)
        if old is None:
            final.pop("supersedes", None)   # what it was to replace ended in the meantime
        # No choice in the answer means what the form proposed.
        chosen = dict(lifetime.choices(fact.get("lifetime"))).get(content.get("holds"))
        final["lifetime"] = chosen or offer or fact.get("lifetime") or dict(lifetime.PERMANENT)
        if isinstance(content.get("why"), str):
            final.pop("reason", None)
            if content["why"].strip():
                final["reason"] = " ".join(content["why"].split())[:300]
        problem = None
        if len(text) > 200:
            problem = "the edited text has %d characters and 200 is the most" % len(text)
        elif not gate.one_sentence(text):
            problem = "the edited text is more than one sentence"
        if problem is None:
            fact_id = store_module.new_fact_id()
            try:
                # Two events: what was proposed and kept, and the person's yes to it.
                event = store.append("fact.added", fact=fact_id, session=session or "", source=source, **final)
                store.append("fact.confirmed", fact=fact_id, session=session or "", source=source)
            except secrets.SecretRefused as error:
                problem = "the text holds %s, and nothing that holds a secret is kept" % ", ".join(error.reasons)
            except store_module.InvalidEvent as error:
                problem = str(error)
        if problem is not None:
            if waiting is None:
                pending.add(store, fact, session, source)
            return "invalid", 'Not saved: %s. "%s" waits for /facts:review.' % (problem, fact["text"])
        if waiting is not None:
            pending.remove(store, waiting["id"])
        pending.settle(store, fact["text"])
        return "saved", render.notice(event, old)
    if action == "decline":
        pending.decline(store, fact)
        if waiting is not None:
            pending.remove(store, waiting["id"])
        pending.settle(store, fact["text"])
        return "declined", 'Declined: "%s". It will not be offered again.' % fact["text"]
    if waiting is None:
        pending.add(store, fact, session, source)
    return "later", 'Kept for later: "%s". Go through such remarks with /facts:review.' % fact["text"]


def _later(store, fact, source, session, why):
    from facts import pending

    pending.add(store, fact, session, source)
    return ("Not saved yet: %s. It waits for the person's yes or no. Show the person this line as it is:\n"
            'Kept for later: "%s". Go through such remarks with /facts:review.' % (why, fact["text"]))


def _evidence(store, session, item):
    """The id of the `lesson.evidence` event for a piece of the session's evidence; written once."""
    from facts import lessons

    if item.get("event"):
        return item["event"]
    event = store.append("lesson.evidence", session=session or "", source="system", check=item["check"],
                         failed=item["failed"], passed=item["passed"])
    lessons.set_event(store, session, item["key"], event["id"])
    item["event"] = event["id"]
    return event["id"]


def remember(arguments):
    from facts import gate, lessons, lifetime, pending, render, secrets, settings, store as store_module, strategies

    store = _store()
    kind = arguments.get("kind")
    strategy = strategies.for_kind(kind)
    if strategy is None:
        raise Refused("Not saved. kind must be decision, rule or lesson.")
    for name in ("text", "quote", "reason"):
        if arguments.get(name) is not None and not isinstance(arguments[name], str):
            raise Refused("Not saved. %s must be text." % name)
    session, agent = gate.find_call(store, arguments)
    known = [fact for fact in store.facts().values() if fact.get("kind") in strategy.kinds]
    context = {
        "typed": gate.prompts(store, session) if session else [],
        "facts": [fact for fact in known if fact["status"] == "active"],
        "files": store.files(),
        "agent": agent,
        "store": store,
        "ended": [fact for fact in known if fact["status"] == "expired"
                  and (fact.get("lifetime") or {}).get("type") == "session"],
        "evidence": lessons.found(store, session) if session and not agent else {},
    }
    decision = strategy.admit(arguments, context)
    if decision.tier == "duplicate":
        return decision.hint
    if decision.tier == "refuse":
        raise Refused("Not saved. %s" % decision.hint)
    if decision.tier == "alike":
        raise Refused(
            "Not saved yet. %s:\n%s\n"
            "Call remember again with the same fields and `supersedes`: the id of the fact that the new one "
            "replaces (the old one leaves the list and stays in the history; if the new one holds only for a while, "
            "the old one comes back by itself when it ends, so pass the id then too), or \"none\" if the new one is a "
            "separate fact that holds beside %s. If it only says again what is recorded, do not call again."
            % ("This current fact looks like the new one" if len(decision.alike) == 1
               else "These current facts look like the new one",
               "\n".join(render.fact_line(fact) for fact in decision.alike),
               "it" if len(decision.alike) == 1 else "them"))
    fact, source = decision.fact, decision.source
    note = decision.hint
    try:
        settled = decision.tier == "ask" and (pending.is_declined(store, fact)
                                              or pending.find(store, fact["text"]) is not None)
        if decision.cited and decision.tier in ("active", "ask", "pending") and not settled:
            # What the hooks saw goes into the log first; the lesson then points at it.
            fact = dict(fact, evidence=[_evidence(store, session, item) for item in decision.cited])
            note = "; ".join("`%s` failed, then `%s` passed" % (_clip(item["failed"], 80), _clip(item["passed"], 80))
                             for item in decision.cited[:2])
            note = "Seen in this session: %s." % note
        if decision.tier == "amend":
            store.append("fact.confirmed", fact=fact["fact"], session=session or "", source="user-quote",
                         reason=decision.reason)
            return ('Saved. Show the person this line as it is:\nReason added to "%s": %s (%s).'
                    % (fact["text"], decision.reason, fact["fact"]))
        if decision.tier == "pending":
            return _later(store, fact, source, session, "facts are saved from the main conversation only, "
                                                        "and this call came from a subagent")
        why = settings.why(gate.call_settings(store, arguments).get("why"))
        if decision.tier == "active":
            again = None
            if decision.again and WIRE.can_ask() and pending.form_allowed(store, session):
                # Said for one session before, and now again: maybe it is meant to last.
                again = _ask(fact, "You said this in an earlier session too.", offer=AGAIN)
            if again is not None and again.get("action") == "accept":
                outcome, line = _settle(store, fact, source, session, again, offer=AGAIN)
            elif again is None and why == "form" and "reason" not in fact and fact.get("quote") \
                    and WIRE.can_ask():
                # The person chose to be asked for the why of every rule: their form, not counted.
                outcome, line = _settle(store, fact, source, session, _ask(fact))
            else:
                old = _replaced(store, fact)
                event = store.append("fact.added", fact=store_module.new_fact_id(), session=session or "",
                                     source=source, **fact)
                pending.settle(store, fact["text"])
                text = "Saved. Show the person this line as it is:\n%s" % render.notice(event, old)
                if why == "ask" and "reason" not in fact and fact.get("quote"):
                    text += ("\nNo reason is recorded. Ask the person why, once, in one short line. If they "
                             "answer, call remember again with the same text and quote and their answer as "
                             "reason; if they do not, leave it.")
                return text
        else:  # ask: they said it, but not as a rule
            if pending.is_declined(store, fact):
                raise Refused("Not saved. The person already said no to this remark; do not offer it again. "
                              "If they now state it as a rule, quote those words.")
            if pending.find(store, fact["text"]) is not None:
                return "Not saved yet: this remark already waits for the person's yes or no (/facts:review)."
            if not WIRE.can_ask():
                return _later(store, fact, source, session, "the form cannot open here")
            if not pending.form_allowed(store, session):
                return _later(store, fact, source, session, "%d forms were already shown in this session"
                              % pending.FORM_LIMIT)
            outcome, line = _settle(store, fact, source, session, _ask(fact, note))
    except secrets.SecretRefused as error:
        raise Refused("Not saved: the text holds %s. Nothing that holds a secret is kept. Say the fact "
                      "without the value." % ", ".join(error.reasons))
    except store_module.InvalidEvent as error:
        raise Refused("Not saved. %s" % error)
    if outcome == "saved":
        return "Saved: the person confirmed it in the form. Show them this line as it is:\n%s" % line
    if outcome == "declined":
        return "Not saved: the person said no in the form. Do not offer it again. Say no more than:\n%s" % line
    if outcome == "later":
        return ("Not saved yet: the person left the form for later. Do not ask them about it. "
                "Show them this line as it is:\n%s" % line)
    return "%s Tell the person." % line


def list_facts(arguments):
    from facts import recall, render

    from facts import pending

    store = _store()
    if arguments.get("history") is True:
        everything = store.facts()
        gone = sorted((fact for fact in everything.values() if fact["status"] in ("superseded", "retired", "expired")),
                      key=lambda fact: (fact.get("ts", ""), fact["fact"]))
        if not gone:
            return "No fact was replaced or ended yet."
        return "No longer hold (the history is in .facts/events.jsonl):\n%s" % "\n".join(
            render.history_line(fact, everything) for fact in gone[-HISTORY_SHOWN:])
    facts = sorted(store.current(), key=lambda fact: (fact.get("ts", ""), fact["fact"]))
    waiting = len(pending.items(store))
    waiting = "\n%d remark%s for the person's yes or no: /facts:review." % (
        waiting, " waits" if waiting == 1 else "s wait") if waiting else ""
    if not facts:
        return "No facts are recorded for this project yet." + waiting
    about = arguments.get("about")
    if isinstance(about, str) and recall.words(about):
        wanted = recall.words(about)
        narrowed = []
        for fact in facts:
            matchers = fact.get("matchers") or {}
            hay = recall.words(" ".join([fact.get("text", ""), fact.get("reason", "")]
                                        + [entry for entries in matchers.values() for entry in entries]))
            if recall.shared_words(wanted, hay):
                narrowed.append(fact)
        if not narrowed:
            return "Nothing recorded about that. %d facts are recorded in all; call list without `about`." % len(facts)
        facts = narrowed
    lines = []
    for fact in facts:
        lines.append("%s [%s]" % (render.fact_line(fact), render.scope_of(fact).lower()))
    return "\n".join(lines) + waiting


ASKED_TO_END = ("forget", "drop", "remove", "retire", "delete", "undo", "lift")


def forget(arguments):
    from facts import blocking, gate, render, secrets, store as store_module

    store = _store()
    wanted = arguments.get("id")
    if not isinstance(wanted, str) or not wanted.strip():
        raise Refused("id is missing: the fact id, such as f-1a2b3c4d.")
    wanted = wanted.strip().strip("`")
    current = dict((fact["fact"], fact) for fact in store.current())
    fact = current.get(wanted)
    if fact is None:
        raise Refused("No current fact has the id %s. Call list to see the ids." % wanted[:40])
    session, _ = gate.find_call(store, arguments)
    if blocking.blocks(fact):
        # A rule that stops calls is not ended on Claude's word alone: the person must have asked.
        said = " ".join(gate.prompts(store, session)) if session else ""
        if not any(gate.in_words(word, said) for word in ASKED_TO_END):
            raise Refused("Not ended. This rule blocks, and only the person can end it: nothing they typed in "
                          "this session asks for that. Tell them they can type: forget %s" % wanted)
    reason = arguments.get("reason")
    reason = " ".join(reason.split())[:300] if isinstance(reason, str) and reason.strip() else "ended on request"
    try:
        store.append("fact.retired", fact=wanted, session=session or "", source="inferred", reason=reason)
    except secrets.SecretRefused:
        store.append("fact.retired", fact=wanted, session=session or "", source="inferred",
                     reason="ended on request")
    except store_module.InvalidEvent as error:
        raise Refused("Not ended. %s" % error)
    line = 'Ended: "%s" (%s). It stays in the history and is no longer brought up.' % (fact["text"], wanted)
    old = store.facts().get(fact.get("supersedes"))
    if old is not None and old["status"] == "active":
        # It had replaced another fact: ending it is the undo of that.
        line += " %s" % render.back(old)
    return line


UPDATE, RETIRE, KEEP = "update it", "retire it", "keep it as it is"


def _ask_stale(fact, reason):
    """The form for a fact whose anchor is gone: update, retire or keep."""
    from facts import render

    lines = ["This fact may be out of date: %s." % reason, "",
             '"%s"' % _clip(fact["text"], 200),
             "Added by %s on %s. Applies: %s" % (fact.get("author", "?"), fact.get("ts", "")[:10],
                                                 render.scope_of(fact).lower()),
             "",
             "Update: correct the wording, and say where the code is now if it moved. Retire: the fact ends. "
             "Keep: it holds as it is and is no longer tied to what is gone.",
             "Decline or Escape leaves it flagged, for /facts:review."]
    return WIRE.ask("\n".join(lines), {"type": "object", "properties": {
        "text": {"type": "string", "title": "Fact", "description": "One sentence. Edit the wording if needed.",
                 "default": fact["text"], "maxLength": 200},
        "now_at": {"type": "string", "title": "Now at (optional)", "maxLength": 300,
                   "description": "The file or folder it moved to, from the top of the project."},
        "what": {"type": "string", "title": "What now", "description": "What to do with the fact.",
                 "enum": [UPDATE, RETIRE, KEEP], "default": KEEP}}, "required": ["what"]})


def _settle_stale(store, fact, session, answer):
    """Do what the person answered about a stale fact. Returns (outcome, line): done, invalid or later."""
    from facts import anchors, gate, secrets, store as store_module

    if answer.get("action") != "accept":
        return "later", 'Left as it is: "%s" stays marked as maybe out of date (/facts:review).' % fact["text"]
    content = answer.get("content") if isinstance(answer.get("content"), dict) else {}
    identity = fact["fact"]
    if content.get("what") == RETIRE:
        store.append("fact.retired", fact=identity, session=session or "", source="user-quote",
                     reason=("its code is gone: %s" % (fact.get("stale_reason") or "an anchor is gone"))[:300])
        return "done", 'Ended: "%s" (%s). It stays in the history.' % (fact["text"], identity)
    text = content.get("text")
    text = " ".join(text.split()) if isinstance(text, str) and text.strip() else fact["text"]
    place = content.get("now_at")
    place = place.strip() if isinstance(place, str) else ""
    # An edited sentence or a new path is an update, whatever the choice says.
    problem = None
    if len(text) > 200:
        problem = "the edited text has %d characters and 200 is the most" % len(text)
    elif not gate.one_sentence(text):
        problem = "the edited text is more than one sentence"
    gone = anchors.dead(store, fact)
    kept = anchors.living(store, fact)
    move = None
    if problem is None and place:
        symbol = gone[0].get("symbol") if gone else None
        place, problem = anchors.new_place(store, place, symbol)
        if problem is None:
            if gone:
                move = (gone[0]["path"], place)
            if not any(anchor["path"] == place for anchor in kept):
                kept.append(anchors.fresh(store, place, symbol))
    if problem is not None:
        return "invalid", 'Not changed: %s. "%s" stays marked as maybe out of date.' % (problem, fact["text"])
    try:
        if text != fact["text"]:
            store.append("fact.confirmed", fact=identity, session=session or "", source="user-quote", text=text)
        if move is not None and move[0] != move[1]:
            store.append("fact.anchor_moved", fact=identity, session=session or "", source="user-quote",
                         **{"from": move[0], "to": move[1]})
        updated = text != fact["text"] or bool(place)
        store.append("fact.unstale", fact=identity, session=session or "", source="user-quote",
                     reason=anchors.UPDATED if updated else anchors.KEPT, anchors=kept)
    except secrets.SecretRefused as error:
        return "invalid", 'Not changed: the text holds %s. "%s" stays marked as maybe out of date.' % (
            ", ".join(error.reasons), fact["text"])
    except store_module.InvalidEvent as error:
        return "invalid", 'Not changed: %s. "%s" stays marked as maybe out of date.' % (error, fact["text"])
    if updated:
        return "done", 'Updated: "%s"%s (%s).' % (text, " now points at %s" % place if place else "", identity)
    return "done", 'Kept: "%s" holds as it is (%s).' % (text, identity)


def _review_stale(store, session, lines):
    """Walk the facts whose code is gone. Returns (how many still wait, the walk was stopped)."""
    from facts import anchors

    anchors.sweep(store, session)   # the code may have come back, or been renamed, since the flag
    stale = sorted((fact for fact in store.current() if fact.get("stale")),
                   key=lambda fact: (fact.get("ts", ""), fact["fact"]))
    left = len(stale)
    for fact in stale:
        reason = fact.get("stale_reason") or "the code it points at is gone"
        outcome, line = _settle_stale(store, fact, session, _ask_stale(fact, reason))
        lines.append(line)
        if outcome == "later":
            return left, True
        if outcome == "done":
            left -= 1
    return left, False


def review(arguments):
    """Walk what waits for the person, one form each: facts whose code is gone, then the waiting
    remarks. Escape stops the walk; the rest keep waiting."""
    from facts import gate, lifetime, pending, typed

    store = _store()
    only_stale = arguments.get("stale") is True
    stale = [fact for fact in store.current() if fact.get("stale")]
    waiting = [] if only_stale else pending.items(store)
    if not waiting and not stale:
        return "No fact is marked as out of date." if only_stale else "Nothing waits for review."
    if not WIRE.can_ask():
        return "The form cannot open here, so nothing was changed. %d waiting:\n%s" % (
            len(waiting) + len(stale), "\n".join(
                ['- "%s" (may be out of date: %s)' % (fact["text"], fact.get("stale_reason") or "?")
                 for fact in stale] + ['- "%s"' % item["fact"]["text"] for item in waiting]))
    session, _ = gate.find_call(store, arguments)
    lines = []
    if stale:
        still, stopped = _review_stale(store, session, lines)
        if still:
            lines.append("%d fact%s may still be out of date: /facts:review." % (still, "" if still == 1 else "s"))
        if stopped or not waiting:
            if stopped and waiting:
                lines.append("%d remark%s: /facts:review." % (
                    len(waiting), " still waits" if len(waiting) == 1 else "s still wait"))
            return "Show the person these lines as they are:\n%s" % "\n".join(
                lines or ["No fact is out of date any more."])
    known = set(typed.normalise(fact.get("text", "")).rstrip(".") for fact in store.current())
    left = len(waiting)
    for item in waiting:
        fact = item["fact"]
        # The project may have moved on since the remark was made.
        _, hint = gate.check_matchers(fact.get("matchers"), store.files())
        life = fact.get("lifetime") if isinstance(fact.get("lifetime"), dict) else None
        over = life is not None and (
            lifetime.check(life, store)[1] is not None
            or (life.get("type") == "session" and item.get("session", "") != (session or "")))
        if hint or over or typed.normalise(fact["text"]).rstrip(".") in known:
            pending.remove(store, item["id"])
            left -= 1
            lines.append('Dropped: "%s". %s' % (
                fact["text"], "It names a path that is no longer in the project." if hint
                else "Its time is over." if over else "It is already known."))
            continue
        if life is not None:
            fact = dict(fact, lifetime=lifetime.check(life, store)[0])
        answer = _ask(fact)
        outcome, line = _settle(store, fact, item.get("source") or "user-quote", session, answer, waiting=item)
        if outcome == "later":
            break
        lines.append(line)
        if outcome in ("saved", "declined"):
            left -= 1
    if left:
        lines.append("%d still wait%s: /facts:review." % (left, "s" if left == 1 else ""))
    return "Show the person these lines as they are:\n%s" % "\n".join(lines)


HANDLERS = {"remember": remember, "list": list_facts, "forget": forget, "review": review}


def call_tool(name, arguments):
    """Run one tool. Returns (text, is_error)."""
    handler = HANDLERS.get(name)
    if handler is None:
        return "Unknown tool: %s" % name, True
    if not isinstance(arguments, dict):
        arguments = {}
    try:
        return handler(arguments), False
    except Refused as error:
        return str(error), True
    except Exception as error:  # our own fault: say so, note it, keep serving
        try:
            _store().log_error("mcp:%s" % name, error)
        except Exception:
            pass
        return "The facts plugin failed here (%s); nothing was changed. Go on without it." % (
            error.__class__.__name__), True


def answer(message):
    """The reply to one JSON-RPC message, or None for a notification."""
    method = message.get("method")
    identity = message.get("id")
    if method is None or identity is None:
        return None
    params = message.get("params")
    if not isinstance(params, dict):
        params = {}
    if method == "initialize":
        WIRE.capabilities = params.get("capabilities") or {}
        result = {"protocolVersion": params.get("protocolVersion") or PROTOCOL,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": NAME, "version": VERSION},
                  "instructions": INSTRUCTIONS}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        WIRE.call = identity
        text, failed = call_tool(params.get("name"), params.get("arguments"))
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    elif method == "ping":
        result = {}
    else:
        # Claude Code asks `server/discover` before `initialize`; it falls back on this error.
        return {"jsonrpc": "2.0", "id": identity, "error": {"code": -32601, "message": "not supported: %s" % method}}
    return {"jsonrpc": "2.0", "id": identity, "result": result}


def main():
    if sys.version_info < MINIMUM:
        return 0
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)
    while True:
        message = WIRE.receive()
        if message is None:
            return 0
        reply = answer(message)
        if reply is not None:
            WIRE.send(reply)


if __name__ == "__main__":
    sys.exit(main())
