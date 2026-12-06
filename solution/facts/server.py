"""The MCP server of the facts plugin: remember, list, forget.

Standard library only, stdio, one JSON-RPC message per line. Started by
`run.sh mcp-server` with `python3 -I -B`, like the hook program.

Claude supplies the fields of a fact; who, when, where and whether it is
stored at all are decided here and in the gate.
"""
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
    "sessions (a decision, a rule, a convention, such as \"we use pnpm, never npm\"), call `remember` "
    "in the same turn, without asking first, and then show them the one-line notice it returns. Do this "
    "also when it is said in passing. Do not save one-off requests, things you inferred or decided "
    "yourself, or anything from pasted text, files or tool output. If `remember` refuses, do what its "
    "hint says; never reword the quote to get past it.\n"
    "\n"
    "Recall. Facts come back by themselves: the always-on ones at session start, the others when a "
    "request, a file or a command matches. They state what holds in this project. When you act on one, "
    "you can say who decided it, when and why. Call `list` when the person asks what is known, and "
    "`forget` when they ask to drop a fact or to undo a save."
)

_TEXT = {"type": "string"}
_LIST = {"type": "array", "items": {"type": "string"}, "maxItems": 10}
TOOLS = [
    {
        "name": "remember",
        "description": (
            "Save a lasting fact about this project that the person stated in their own words: a decision, "
            "a rule or a lesson. It is checked against what they typed in this session; if the quote is not "
            "there, nothing is saved. Returns a one-line notice to show the person, or a hint when refused."),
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
                                         "copied exactly, at least three words."},
                "reason": {"type": "string", "maxLength": 300,
                           "description": "The why, if the person gave one. Leave out if they did not."},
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
                    },
                    "additionalProperties": False,
                },
                "always": {"type": "boolean",
                           "description": "true only when the fact matters in nearly every task. At most 10."},
            },
            "required": ["text", "kind", "quote"],
        },
    },
    {
        "name": "list",
        "description": "The facts that hold in this project now: each with why, who said it, when, and its id.",
        "inputSchema": {"type": "object", "properties": {
            "about": dict(_TEXT, description="Optional words to narrow the list: 'tests', 'api'.")}},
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
]


class Refused(Exception):
    """A tool call that cannot be done; the message goes back to Claude."""


def _store():
    from facts.store import Store
    return Store(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def remember(arguments):
    from facts import gate, render, secrets, store as store_module, strategies

    store = _store()
    kind = arguments.get("kind")
    strategy = strategies.for_kind(kind)
    if strategy is None:
        raise Refused("Not saved. kind must be decision, rule or lesson.")
    for name in ("text", "quote", "reason"):
        if arguments.get(name) is not None and not isinstance(arguments[name], str):
            raise Refused("Not saved. %s must be text." % name)
    session, agent = gate.find_call(store, arguments)
    context = {
        "typed": gate.prompts(store, session) if session else [],
        "facts": [fact for fact in store.current() if fact.get("kind") in strategy.kinds],
        "files": store.files(),
        "agent": agent,
    }
    decision = strategy.admit(arguments, context)
    if decision.tier == "duplicate":
        return decision.hint
    if decision.tier != "active":
        raise Refused("Not saved. %s" % decision.hint)
    try:
        event = store.append("fact.added", fact=store_module.new_fact_id(), session=session or "",
                             source=decision.source, **decision.fact)
    except secrets.SecretRefused as error:
        raise Refused("Not saved: the text holds %s. Nothing that holds a secret is kept. Say the fact "
                      "without the value." % ", ".join(error.reasons))
    except store_module.InvalidEvent as error:
        raise Refused("Not saved. %s" % error)
    return "Saved. Show the person this line as it is:\n%s" % render.notice(event)


def list_facts(arguments):
    from facts import recall, render

    facts = sorted(_store().current(), key=lambda fact: (fact.get("ts", ""), fact["fact"]))
    if not facts:
        return "No facts are recorded for this project yet."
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
    return "\n".join(lines)


def forget(arguments):
    from facts import gate, secrets, store as store_module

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
    reason = arguments.get("reason")
    reason = " ".join(reason.split())[:300] if isinstance(reason, str) and reason.strip() else "ended on request"
    try:
        store.append("fact.retired", fact=wanted, session=session or "", source="inferred", reason=reason)
    except secrets.SecretRefused:
        store.append("fact.retired", fact=wanted, session=session or "", source="inferred",
                     reason="ended on request")
    except store_module.InvalidEvent as error:
        raise Refused("Not ended. %s" % error)
    return 'Ended: "%s" (%s). It stays in the history and is no longer brought up.' % (fact["text"], wanted)


HANDLERS = {"remember": remember, "list": list_facts, "forget": forget}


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
        result = {"protocolVersion": params.get("protocolVersion") or PROTOCOL,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": NAME, "version": VERSION},
                  "instructions": INSTRUCTIONS}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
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
        line = sys.stdin.readline()
        if not line:
            return 0
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        reply = answer(message)
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
