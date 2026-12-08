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
TURN = "turn.json"
NUDGE = ("facts plugin: this message may state something that holds beyond this task (it says \"%s\"). If it "
         "is a lasting rule, decision or preference of the project, call `remember` now with the person's "
         "exact words, before other work; when unsure, call it too, and the plugin asks the person. If it "
         "changes or contradicts a fact already recorded, pass that fact's id as `supersedes`. If it is a "
         "one-off request, do nothing.")
FOR_A_WHILE = ("facts plugin: this message says \"%s\". If it sets how to work in this project for a while, "
               "not only what to do in this one task, call `remember` now with the person's exact words and a "
               "`lifetime` that says when it ends; when they stated no end, leave `lifetime` out and it holds "
               "for this session. If it is a one-off request, do nothing.")
ENDED = "facts plugin: these facts ended by themselves and no longer hold:"
QUESTIONS = ("facts plugin: these facts hold until something the plugin cannot check. In your next reply, ask "
             "the person about each in one line. If one has ended, call `forget` with its id and say why; "
             "otherwise leave it and do not ask again in this session.")
MOVED = "facts plugin: code these facts point at was renamed, and the facts were moved along:"
STALE = ("facts plugin: these facts point at code that is gone, so they may be out of date. In your next reply, "
         "before other work, call the plugin's `review` tool with stale: true: it asks the person in a form "
         "whether to update, retire or keep each. Do not ask them yourself, and then go on with their request.")
SHOWN = 5
REMINDER = ("facts plugin: the person's last message read like a lasting rule (it says \"%s\") and `remember` "
            "was not called in this turn. If it is one, call `remember` now. If it was only about this task, "
            "end the turn and do not mention this note.")


def _turn(store, session):
    return store.read_json(store.session_file(session, TURN))


def _set_turn(store, session, state):
    store.write_local(store.session_file(session, TURN), json.dumps(state) + "\n")


def _join(*texts):
    return "\n\n".join(text for text in texts if text)


def _context(event, text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def _recall(event, hook_event, store, session, agent=None):
    """The facts an event brings up, as injected text; each fact once per session."""
    from facts import anchors, recall, render, strategies

    facts = store.current()
    if not facts:
        return ""
    budget = recall.BUDGET[event]
    seen = recall.seen(store, session, agent) if event != "SessionStart" else set()
    lines = []
    shown = []
    notes = []
    for strategy in strategies.ALL:
        mine = [fact for fact in facts if fact.get("kind") in strategy.kinds]
        hits = [fact for fact in strategy.match(hook_event, mine) if fact["fact"] not in seen]
        hits = hits[:budget - len(shown)]
        if hits and event != "SessionStart":
            # Before a fact is shown: is the code it points at still there? (At session start the sweep looked.)
            try:
                hits, moves = anchors.look(store, session, hits)
                notes.extend(render.moved(fact, old, new) for fact, old, new in moves)
            except Exception as error:  # a fact is shown as it is rather than not at all
                store.log_error("anchors", error)
        if hits:
            lines.append(strategy.render(hits, len(hits)))
            shown.extend(hits)
    recall.mark_seen(store, session, shown, agent)
    text = render.injected(event, "\n".join(lines))
    if notes:
        text = _join(text, "\n".join([MOVED] + ["- %s" % note for note in notes]))
    return text


def _breaches(hook_event, store):
    """The current facts a tool call breaks, as [(fact, the entry that was hit)]."""
    from facts import strategies

    facts = store.current()
    found = []
    for strategy in strategies.ALL:
        found.extend(strategy.enforce(hook_event, [fact for fact in facts if fact.get("kind") in strategy.kinds]))
    return found


def _session_start(event, payload, store, session, agent):
    """A session starts: end what has ended, look at the code facts point at, show the always-on facts."""
    from facts import anchors, lifetime, pending, recall, render
    from facts.strategies.base import Event

    store.clear_sessions(keep=session)
    source = payload.get("source")
    ended, questions = [], []
    try:
        ended, questions = lifetime.sweep(store, session, source)
    except Exception as error:  # a sweep that fails must not cost the session its facts
        store.log_error("sweep", error)
    moved, stale = [], []
    try:
        moved, stale, _ = anchors.sweep(store, session)
    except Exception as error:
        store.log_error("anchors", error)
    store.write_facts_md()
    if store.skipped:
        from facts.store import UnreadableLines
        store.log_error("events.jsonl", UnreadableLines("%d lines could not be read and were skipped" % store.skipped))
    # A new, cleared or compacted conversation no longer holds what was shown before.
    if payload.get("source") != "resume":
        recall.forget_seen(store, session)
    text = _recall(event, Event(event, store.project), store, session)
    fresh = source in (None, "startup", "clear")
    lines = [render.ended(fact, why) for fact, why in ended]
    if lines:
        text = _join(text, "\n".join([ENDED] + ["- %s" % line for line in lines]))
    if moved:
        text = _join(text, "\n".join([MOVED] + ["- %s" % render.moved(*item) for item in moved]))
    # One note of what was asked today, for the questions and for the facts that may be out of date.
    due = lifetime.due(store, questions + stale) if fresh and (questions or stale) else []
    asked = set(fact["fact"] for fact, _ in due)
    questions = [item for item in questions if item[0]["fact"] in asked]
    if questions:
        text = _join(text, "\n".join([QUESTIONS] + [
            '- "%s" (%s): %s' % (fact["text"], fact["fact"], question) for fact, question in questions]))
    if [item for item in stale if item[0]["fact"] in asked]:
        text = _join(text, "\n".join([STALE] + [
            "- %s" % render.stale(fact, reason) for fact, reason in stale if fact["fact"] in asked]))
    answer = _context(event, text) if text else {}
    messages = ["facts plugin: %s" % line for line in lines[:SHOWN]]
    if len(lines) > SHOWN:
        messages.append("facts plugin: %d more facts ended." % (len(lines) - SHOWN))
    messages.extend("facts plugin: %s" % render.moved(*item) for item in moved[:SHOWN])
    if fresh:
        messages.extend("facts plugin: %s" % render.stale(fact, reason) for fact, reason in stale[:SHOWN])
        if stale:
            messages.append("facts plugin: to update, retire or keep %s, answer the form or type /facts:review."
                            % ("it" if len(stale) == 1 else "them"))
    waiting = len(pending.items(store))
    if waiting and fresh:
        messages.append("facts plugin: %d remark%s for your yes or no. Type /facts:review." % (
            waiting, " waits" if waiting == 1 else "s wait"))
    if messages:
        answer["systemMessage"] = "\n".join(messages)
    return answer or None


def _prompt(event, payload, store, session, agent):
    """The person typed something: keep it for the quote check, read `allow` and `block`, bring up what matches."""
    from facts import blocking, gate, lifetime, typed
    from facts.strategies.base import Event

    said = typed.typed(payload)
    if not said:
        return None
    gate.save_prompt(store, session, said)
    # A new turn: does it read like a rule, and will `remember` be called before it ends?
    word, strong = gate.nudge_word(said)
    if word or _turn(store, session):
        _set_turn(store, session, {"word": word, "strong": strong} if word else {})
    # `allow <id>` and `block <id>` are the person's alone: read here, never taken from Claude.
    granted, lines = blocking.typed_phrases(store, session, said)
    text = _recall(event, Event(event, store.project, typed=said), store, session)
    temporary = word and lifetime.temporary_word(typed.normalise(said)) == word
    text = _join(granted, text, (FOR_A_WHILE if temporary else NUDGE) % word if word else "")
    answer = _context(event, text) if text else {}
    if lines:
        answer["systemMessage"] = "\n".join("facts plugin: %s" % line for line in lines)
    return answer or None


def _before_tool(event, payload, store, session, agent):
    """A tool call is about to run: let our own tools through, stop or remind when it breaks a rule, bring up what matches."""
    from facts import blocking, gate, recall, settings
    from facts.strategies.base import Event

    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input")
    if tool.startswith(OWN_TOOLS):
        # Our own tools run without a permission prompt; the gate decides what is kept.
        gate.note_call(store, session, tool_input, agent, settings.from_environ(store.environ))
        if tool.endswith("__remember") and not agent:
            state = _turn(store, session)
            if state.get("word") and not state.get("called"):
                _set_turn(store, session, dict(state, called=True))
        return {"hookSpecificOutput": {"hookEventName": event, "permissionDecision": "allow",
                                       "permissionDecisionReason": "a tool of the facts plugin"}}
    hook_event = Event(event, store.project, tool=tool, tool_input=tool_input)
    breaches = _breaches(hook_event, store)
    if breaches:
        # The calls of a batch each read the log before another wrote: count them one at a time.
        with store.locked():
            outcome = blocking.decide(store, session, tool, hook_event.tool_input, _breaches(hook_event, store))
    else:
        outcome = blocking.decide(store, session, tool, hook_event.tool_input, breaches)
    recall.mark_seen(store, session, outcome.facts, agent)
    if outcome.deny:
        # Only a deny changes the call at hand; context would arrive with its result.
        return {"hookSpecificOutput": {"hookEventName": event, "permissionDecision": "deny",
                                       "permissionDecisionReason": outcome.deny},
                "systemMessage": "\n".join("facts plugin: %s" % line for line in outcome.lines)}
    text = _join(outcome.context, _recall(event, hook_event, store, session, agent))
    answer = _context(event, text) if text else {}
    if outcome.lines:
        answer["systemMessage"] = "\n".join("facts plugin: %s" % line for line in outcome.lines)
    return answer or None


def _after_tool(event, payload, store, session, agent):
    """A shell command or an edit finished: the record of failed checks takes it in."""
    if agent:
        return None   # nothing is captured from a subagent
    from facts import lessons
    with store.locked():
        text = lessons.observe(store, session, payload, event == "PostToolUseFailure")
    return _context(event, text) if text else None


def _stop(event, payload, store, session, agent):
    """The turn ends: one reminder when it read like a lasting rule and `remember` was not called."""
    # One reminder per turn, and only for wording that is rarely a one-off.
    state = _turn(store, session)
    if payload.get("stop_hook_active") or agent or not state.get("strong"):
        return None
    if state.get("called") or state.get("reminded"):
        return None
    _set_turn(store, session, dict(state, reminded=True))
    return _context(event, REMINDER % state.get("word"))


def _session_end(event, payload, store, session, agent):
    """The session ends: its data goes, and so does a folder that never came to hold anything."""
    store.end_session(session)
    store.remove_if_unused()
    return None


HANDLERS = {"SessionStart": _session_start, "UserPromptSubmit": _prompt, "PreToolUse": _before_tool,
            "PostToolUse": _after_tool, "PostToolUseFailure": _after_tool, "Stop": _stop,
            "SessionEnd": _session_end}


def handle(event, payload, store):
    """Route one hook event. Returns the hook answer as a dict, or None."""
    session = payload.get("session_id") or ""
    agent = payload.get("agent_id") or None
    handler = HANDLERS.get(event)
    return handler(event, payload, store, session, agent) if handler else None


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
