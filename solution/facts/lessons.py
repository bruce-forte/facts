"""Lessons from failures: which check failed in this session, and what later passed.

The PostToolUse and PostToolUseFailure hooks call `observe` for every shell
command and every edit. It keeps a small record per session (the commands,
never their output) and, after a fail-then-pass, returns a nudge for Claude
to record a lesson that cites the evidence.

Evidence is strong when the check passed with no file edited in between: the
command changed (`npm test` failed, `make test` passed) or a setup command ran
(`npm install`). A lesson citing it is saved at once. After an edit the pass is
most often an ordinary bug fix, so the evidence is weak and the person is asked.
"""
import json
import re
import uuid

from . import recall
from . import secrets
from . import typed

STATE = "checks.json"
WINDOW = 20         # how many shell commands and edits a failure stays open for
KEPT = 10           # failures and pieces of evidence kept per session
NUDGE_LIMIT = 3     # nudges per session
LENGTH = 300
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")

# What a command checks, by the words in it.
TASKS = {
    "test": ("test", "tests", "spec", "pytest", "jest", "vitest", "mocha", "rspec", "phpunit", "unittest", "tox",
             "ctest", "playwright", "cypress"),
    "build": ("build", "compile", "bundle"),
    "lint": ("lint", "eslint", "ruff", "flake8", "pylint", "clippy", "rubocop", "shellcheck", "stylelint"),
    "typecheck": ("typecheck", "tsc", "mypy", "pyright"),
    "format": ("format", "fmt", "prettier", "black", "gofmt"),
    "check": ("check",),
    "install": ("install",),
    "migrate": ("migrate", "migration", "migrations"),
    "start": ("start", "dev", "serve"),
    "deploy": ("deploy",),
}
_TASK = dict((word, task) for task, names in TASKS.items() for word in names)
# Programs whose first argument says what they do: the lesson is about `npm test`, not `npm`.
TOOLS = set("""npm pnpm yarn bun make just cargo go docker docker-compose kubectl terraform uv poetry pip pip3
gradle gradlew mvn dotnet composer bundle rake task deno nx turbo mix swift pipenv hatch pdm""".split())
_WRAPS = ("run", "exec", "compose", "run-script")
# A failure of these says nothing about how the project works.
LOOK_ONLY = set("""ls cat head tail grep rg find echo printf pwd which whereis type cd wc sort uniq cut tree stat
file du df diff less more true false test [ git gh""".split())
_PLAIN = re.compile(r"^[A-Za-z][A-Za-z0-9:_.-]*$")
_REDIRECT = re.compile(r"^\d*[<>]")

# Claude often hides a check's exit code (`npm test 2>&1 | tail`, `make test; echo $?`). The hook then
# reads the output, at the moment it arrives and without keeping it: these marks mean the check failed,
_FAILED = re.compile(
    r"npm (?:ERR!|error)|Missing script|command not found|No rule to make target|make(?:\[\d+\])?: \*\*\*"
    r"|\bFAIL(?:ED|URES?)?\b|\b[1-9]\d* (?:failed|failing|failures?|errors?)\b|Traceback \(most recent call last\)"
    r"|ELIFECYCLE|panic:|Cannot find module|ModuleNotFoundError|(?m:^error(?:\[| TS|:))"
    r"|(?i:\bexit(?:ed)?(?: with)?(?: code| status)?[:=]? ?[1-9])")
# and these that it passed. A masked run with neither is taken as a pass that is not sure.
_PASSED = re.compile(r"(?i)\bexit(?: code| status)?[:=]? ?0\b|\bpass(?:ed|ing)?\b|\bok\b|\b0 (?:failed|failures|errors)\b"
                     r"|\bsuccess|\bdone\b|✓|✔")
OUTPUT_READ = 20000

STRONG = ("facts plugin: `%(failed)s` failed earlier in this session and `%(passed)s` has now passed, with no "
          "file edited in between. If this shows how the project really works, so that the next session "
          "should not fail the same way, call `remember` now with kind `lesson`, one sentence that names the "
          "command that works, and evidence [\"%(key)s\"]. No quote is needed; it is saved at once, and you "
          "show the person the line it returns. If the failure was a one-off, do nothing.")
WEAK = ("facts plugin: `%(failed)s` failed earlier in this session and `%(passed)s` has now passed after "
        "changes. If what fixed it was an ordinary bug in the code being worked on, do nothing. If it showed "
        "how the project really works (a setup step, a setting, the right command), call `remember` with kind "
        "`lesson`, one sentence that names the command, and evidence [\"%(key)s\"]. No quote is needed; the "
        "plugin asks the person to confirm it.")


def _clip(text):
    return " ".join(text.split())[:LENGTH]


def _segments(command):
    """The commands of a shell line, each as its words, without `sudo`, `VAR=x` and redirections."""
    found = []
    for segment in recall._SEGMENT.split(command or ""):
        parts = [part for part in segment.split() if not _REDIRECT.match(part)]
        while parts and (parts[0] in recall._PREFIXES or recall._ASSIGNMENT.match(parts[0])):
            parts.pop(0)
        if parts:
            found.append(parts)
    return found


def _describe(parts):
    """(check, prefix, text, has a task word) for one command, or None when it is not worth watching.

    `check` names what is checked ("test"), so that `npm test` and `make test`
    are the same check. `prefix` is how the command starts, the form a
    `commands` matcher takes.
    """
    head = parts[0].rsplit("/", 1)[-1]
    if head in LOOK_ONLY:
        return None
    prefix = [head]
    if head in TOOLS:
        for part in parts[1:3]:
            if not _PLAIN.match(part):
                break
            prefix.append(part)
            if part not in _WRAPS:
                break
    elif head.startswith("python") and len(parts) > 2 and parts[1] == "-m":
        prefix = [head, "-m", parts[2]]
    task = None
    for part in parts[:4]:
        if part.startswith("-"):
            continue
        for piece in re.split(r"[^a-z0-9]+", part.lower()):
            if piece in _TASK:
                task = _TASK[piece]
                break
        if task:
            break
    if task is None and (head not in TOOLS or len(prefix) < 2):
        return None
    return task or " ".join(prefix), " ".join(prefix), _clip(" ".join(parts)), task is not None


def check_of(command, passed=False):
    """(check, prefix, text) for the check a shell line runs, or None.

    For a line that passed, only a check that is the line's last command counts,
    and none when the line has a pipe or `||`: the exit code is then not the check's.
    """
    if not isinstance(command, str):
        return None
    segments = _segments(command)
    if not segments:
        return None
    if passed:
        if "|" in command or command.rstrip().endswith("&"):
            return None
        found = _describe(segments[-1])
        return found[:3] if found else None
    described = [found for found in (_describe(parts) for parts in segments) if found]
    if not described:
        return None
    with_task = [found for found in described if found[3]]
    return (with_task or described)[-1][:3]


def _first_check(command):
    described = [found for found in (_describe(parts) for parts in _segments(command) or []) if found]
    with_task = [found for found in described if found[3]]
    return (with_task or described)[0][:3] if described else None


def _both_in_one_line(command, output):
    """((check, prefix, text) that failed, the one that passed) when one shell line ran both, or None.

    Claude often tries a command and its replacement in one line
    (`npm run build | tail; echo ---; npm run build:css | tail`). The line is such a pair when two of its
    commands are the same check, the output has a mark of failure, and after the last of them a mark of
    passing. Only the order of the output says so, so the pass is never a sure one.
    """
    described = [found for found in (_describe(parts) for parts in _segments(command) or []) if found]
    if len(described) < 2:
        return None
    last = described[-1]
    earlier = [found for found in described[:-1] if found[0] == last[0] and found[2] != last[2]]
    if not earlier:
        return None
    marks = list(_FAILED.finditer(output))
    if not marks or not _PASSED.search(output[marks[-1].end():]):
        return None
    return earlier[0][:3], last[:3]


# ---- the session's record ----------------------------------------------------------

def _output(payload):
    """The text a tool call printed, to look at now; never stored."""
    return "\n".join(typed.strings(payload.get("tool_response")))[-OUTPUT_READ:]


def _load(store, session):
    state = store.read_json(store.session_file(session, STATE))
    # The record is our own file, but a damaged one must not stop the hook: an item is kept when it has
    # what `advance` reads from it.
    for name, texts in (("failed", ("check", "prefix", "command")), ("found", ("key", "name", "check", "failed", "passed"))):
        items = state.get(name) if isinstance(state.get(name), list) else []
        state[name] = [item for item in items if isinstance(item, dict)
                       and all(isinstance(item.get(text), str) for text in texts)
                       and (name != "failed" or isinstance(item.get("at"), int))]
    state["nudged"] = [name for name in state.get("nudged") or [] if isinstance(name, str)] \
        if isinstance(state.get("nudged"), list) else []
    for name in ("n", "edit", "step"):
        if not isinstance(state.get(name), int):
            state[name] = 0
    return state


def _save(store, session, state):
    """False when a command holds a secret: the record then stays as it was."""
    try:
        store.write_local(store.session_file(session, STATE), json.dumps(state, ensure_ascii=False) + "\n")
    except secrets.SecretRefused:
        return False
    return True


def found(store, session):
    """The evidence of this session: {key: {key, check, failed, passed, prefixes, strong, event?}}."""
    return dict((item["key"], item) for item in _load(store, session)["found"])


def set_event(store, session, key, event_id):
    """Note which `lesson.evidence` event a piece of evidence became, so it is written once."""
    state = _load(store, session)
    for item in state["found"]:
        if item["key"] == key:
            item["event"] = event_id
    _save(store, session, state)


def _known(facts, passed):
    return any(fact.get("kind") == "lesson" and any(
        recall.command_matches(pattern, passed) for pattern in (fact.get("matchers") or {}).get("commands") or [])
        for fact in facts)


def observe(store, session, payload, failed):
    """Take in one finished tool call. Returns the nudge to give Claude, or None."""
    tool = payload.get("tool_name")
    if tool not in EDIT_TOOLS and tool != "Bash":
        return None
    tool_input = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    state = _load(store, session)
    nudge = advance(state, tool, tool_input, _output(payload) if tool == "Bash" else "", failed,
                    bool(payload.get("is_interrupt")), lambda passed: _known(store.current(), passed))
    # A command that holds a secret is not kept, and what is not kept is not spoken of.
    return nudge if _save(store, session, state) else None


def advance(state, tool, tool_input, output, failed, interrupted, known):
    """One step of the session's record: `state` takes in a finished tool call. Returns the nudge, or None.

    Reads and writes nothing but `state`. `output` is what the call printed, and `known(command)` says
    whether a lesson about a command that passed is recorded already; it is asked only before a nudge.
    """
    state["n"] += 1
    now = state["n"]
    state["failed"] = [item for item in state["failed"] if now - item["at"] <= WINDOW][-KEPT:]
    if tool in EDIT_TOOLS:
        if not failed:
            state["edit"] = now
        return None
    command = tool_input.get("command")
    sure = True
    masked = False
    masked_line = False
    pair = None
    if not failed and not tool_input.get("run_in_background") and isinstance(command, str):
        pair = _both_in_one_line(command, output)
    if pair:
        # One line ran the command that failed and the one that works: book the first, go on with the second.
        check, prefix, text = pair[0]
        state["failed"].append({"check": check, "prefix": prefix, "command": text, "at": now})
        masked = True
        sure = False
    elif not failed and not tool_input.get("run_in_background") and check_of(command, passed=True) is None \
            and check_of(command) is not None:
        # The exit code is not the check's own: the output has to say how it went.
        if _FAILED.search(output):
            failed = True
            masked_line = True
        elif not output.strip():
            return None
        else:
            masked = True
            sure = _PASSED.search(output) is not None
    if failed:
        described = None if interrupted else check_of(command)
        if described and masked_line:
            # Which command of the line failed is not known; the first one is the one that was tried first.
            described = _first_check(command) or described
        if described:
            check, prefix, text = described
            state["failed"].append({"check": check, "prefix": prefix, "command": text, "at": now})
        return None
    if pair:
        described = pair[1]
    else:
        described = None if tool_input.get("run_in_background") else check_of(command, passed=not masked)
    if not described:
        return None
    check, prefix, text = described
    nudge = None
    mine = [item for item in state["failed"] if item.get("check") == check]
    if mine:
        before = mine[-1]
        state["failed"] = [item for item in state["failed"] if item.get("check") != check]
        if state["edit"] > before["at"]:
            strong = False
        elif before["prefix"] != prefix or state["step"] > before["at"]:
            strong = True
        else:
            strong = None if before["command"] == text else False
        if strong and not sure:
            strong = False
        if strong is not None:
            name = "%s|%s|%s" % (check, before["prefix"], prefix)
            item = next((item for item in state["found"] if item.get("name") == name), None)
            if item is None:
                item = {"key": "v-" + uuid.uuid4().hex[:8], "name": name, "check": check,
                        "task": check in TASKS, "failed": before["command"], "passed": text,
                        "prefixes": [before["prefix"], prefix], "strong": strong}
                state["found"] = (state["found"] + [item])[-KEPT:]
            if name not in state["nudged"] and len(state["nudged"]) < NUDGE_LIMIT \
                    and not known(text):
                state["nudged"].append(name)
                nudge = (STRONG if item.get("strong") else WEAK) % {
                    "failed": item["failed"], "passed": item["passed"], "key": item["key"]}
    state["step"] = now
    return nudge


def matchers_for(items, given):
    """The matchers of a lesson: what Claude gave, plus the commands and the check of its evidence."""
    merged = dict((kind, list(entries)) for kind, entries in (given or {}).items() if isinstance(entries, list))
    for item in items:
        for prefix in item.get("prefixes") or []:
            if prefix not in merged.setdefault("commands", []) and len(merged["commands"]) < 10:
                merged["commands"].append(prefix)
        if item.get("task") and item["check"] not in merged.setdefault("keywords", []) \
                and len(merged["keywords"]) < 10:
            merged["keywords"].append(item["check"])
    return dict((kind, entries) for kind, entries in merged.items() if entries)


def names_command(text, item):
    """Does the lesson's sentence name the command that passed (its program, at least)?"""
    head = typed.normalise((item.get("prefixes") or [""])[-1]).split()[:1]
    return bool(head) and re.search(r"(?<![a-z0-9_-])%s(?![a-z0-9_])" % re.escape(head[0]),
                                    typed.normalise(text)) is not None
