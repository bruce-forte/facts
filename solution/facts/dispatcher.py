"""One program for every hook event. Started by run.sh as a script.

Reads the hook input from stdin and prints the hook answer, if any, to stdout.
It never stops work because of its own fault: any error is written to
`.facts/local/errors.log`, the person is warned once per session, and the exit
code is 0.
"""
import json
import os
import sys

MINIMUM = (3, 9)
WARNING = "facts plugin: %s. Work goes on without it; nothing is remembered or checked."


def _plain_warning(event, text):
    # Used when the store itself cannot be trusted: with nowhere to note that
    # we warned, speak only at session start so the warning comes once.
    if event == "SessionStart":
        sys.stdout.write(json.dumps({"systemMessage": WARNING % text}) + "\n")


OWN_TOOLS = "mcp__plugin_facts_"


def _context(event, text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def _recall(event, hook_event, store, session, agent=None):
    """The facts an event brings up, as injected text; each fact once per session."""
    from facts import recall, render, strategies

    facts = store.current()
    if not facts:
        return ""
    budget = recall.BUDGET[event]
    seen = recall.seen(store, session, agent) if event != "SessionStart" else set()
    lines = []
    shown = []
    for strategy in strategies.ALL:
        mine = [fact for fact in facts if fact.get("kind") in strategy.kinds]
        hits = [fact for fact in strategy.match(hook_event, mine) if fact["fact"] not in seen]
        hits = hits[:budget - len(shown)]
        if hits:
            lines.append(strategy.render(hits, len(hits)))
            shown.extend(hits)
    recall.mark_seen(store, session, shown, agent)
    return render.injected(event, "\n".join(lines))


def handle(event, payload, store):
    """Route one hook event. Returns the hook answer as a dict, or None."""
    from facts import gate, recall, typed
    from facts.strategies.base import Event

    session = payload.get("session_id") or ""
    agent = payload.get("agent_id") or None
    if event == "SessionStart":
        store.clear_sessions(keep=session)
        store.write_facts_md()
        # A new, cleared or compacted conversation no longer holds what was shown before.
        if payload.get("source") != "resume":
            recall.forget_seen(store, session)
        text = _recall(event, Event(event, store.project), store, session)
        return _context(event, text) if text else None
    if event == "UserPromptSubmit":
        said = typed.typed(payload)
        if not said:
            return None
        gate.save_prompt(store, session, said)
        text = _recall(event, Event(event, store.project, typed=said), store, session)
        return _context(event, text) if text else None
    if event == "PreToolUse":
        tool = payload.get("tool_name") or ""
        tool_input = payload.get("tool_input")
        if tool.startswith(OWN_TOOLS):
            # Our own tools run without a permission prompt; the gate decides what is kept.
            gate.note_call(store, session, tool_input, agent)
            return {"hookSpecificOutput": {"hookEventName": event, "permissionDecision": "allow",
                                           "permissionDecisionReason": "a tool of the facts plugin"}}
        text = _recall(event, Event(event, store.project, tool=tool, tool_input=tool_input), store, session, agent)
        return _context(event, text) if text else None
    if event == "SessionEnd":
        store.end_session(session)
        store.remove_if_unused()
    return None


def main(argv):
    event = argv[1] if len(argv) > 1 else ""
    if sys.version_info < MINIMUM:
        _plain_warning(event, "it needs Python %d.%d or newer, and python3 here is %d.%d"
                       % (MINIMUM + tuple(sys.version_info[:2])))
        return 0
    store = None
    payload = {}
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if root not in sys.path:
            sys.path.insert(0, root)
        from facts.store import Store

        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        event = payload.get("hook_event_name") or event
        project = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
        store = Store(project)
        answer = handle(event, payload, store)
        if answer is not None:
            sys.stdout.write(json.dumps(answer) + "\n")
    except Exception as error:
        try:
            store.log_error(event or "?", error)
            if store.first_warning(payload.get("session_id") or ""):
                sys.stdout.write(json.dumps({"systemMessage": WARNING % (
                    "an internal error (%s), noted in .facts/local/errors.log" % error.__class__.__name__)}) + "\n")
        except Exception:
            _plain_warning(event, "an internal error (%s)" % error.__class__.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
