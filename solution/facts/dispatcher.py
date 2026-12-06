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


def handle(event, payload, store):
    """Route one hook event. Returns the hook answer as a dict, or None."""
    session = payload.get("session_id") or ""
    if event == "SessionStart":
        store.clear_sessions(keep=session)
        store.write_facts_md()
    elif event == "SessionEnd":
        store.end_session(session)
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
