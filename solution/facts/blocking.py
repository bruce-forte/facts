"""From reminder to block: what breaks a rule, and what happens then.

Only what a rule forbids can be broken: a command (`forbid_commands`) or a text
in what a file tool would write (`forbid`, inside the rule's `paths` when it has
any). A shell command that writes counts as a file tool: Claude often edits with
`sed -i` or a short script. Where a rule applies (`paths`, `commands`,
`keywords`) only brings it up.

The first breach goes through with a reminder and a `fact.violated` event. The
second, in any session, promotes the rule (`fact.promoted`): that call and every
later one is denied. The person lifts a block for one call by typing
`allow <fact id>`, and makes a rule block at once by typing `block <fact id>`.
Claude can do neither: both are read from the typed text by the hook.
"""
import json
import re

from . import lessons
from . import recall
from . import store as store_module
from . import typed

PASSES = "passes.json"
THRESHOLD = store_module.PROMOTE_AT
SHOWN = 80

# The text a file tool is about to write, and the text it takes away.
_PHRASE = re.compile(r"(?<![a-z0-9_-])(allow|block)\s+(f-[0-9a-f]{8,32})(?![a-z0-9])")
_NEGATED = re.compile(r"(?:\bnot|n't|\bnever|\bdont|\bcannot)\s+(?:\w+\s+)?$")


def forbids(fact):
    """Does the fact forbid anything a tool call can be checked against?"""
    matchers = fact.get("matchers") or {}
    return bool(matchers.get("forbid") or matchers.get("forbid_commands"))


def blocks(fact):
    """Is a breach of this fact denied, rather than reminded of?"""
    return forbids(fact) and (fact.get("enforcement") == "block" or bool(fact.get("promoted"))
                              or fact.get("violations", 0) >= THRESHOLD)


def _clip(text, limit=SHOWN):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + u"…"


def written(tool, tool_input):
    """(file, text to be written, text it replaces) for a file tool, else None."""
    if not isinstance(tool_input, dict):
        return None

    def text(value):
        return value if isinstance(value, str) else ""

    if tool == "Write":
        return tool_input.get("file_path"), text(tool_input.get("content")), ""
    if tool == "Edit":
        return tool_input.get("file_path"), text(tool_input.get("new_string")), text(tool_input.get("old_string"))
    if tool == "MultiEdit":
        edits = [edit for edit in tool_input.get("edits") or [] if isinstance(edit, dict)]
        return (tool_input.get("file_path"), "\n".join(text(edit.get("new_string")) for edit in edits),
                "\n".join(text(edit.get("old_string")) for edit in edits))
    if tool == "NotebookEdit":
        return tool_input.get("notebook_path"), text(tool_input.get("new_source")), ""
    return None


def _count(entry, text):
    """How often `entry` stands in `text`, as it is written and not inside a longer name."""
    before = r"(?<![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", entry[:1]) else ""
    after = r"(?![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", entry[-1:]) else ""
    return len(re.findall(before + re.escape(entry) + after, text))


# ---- a shell command that writes -------------------------------------------------

_STEP = re.compile(r"&&|\|\||[;\n]")           # a pipeline stays one step
_QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
_TO_FILE = re.compile(r"(?<![0-9&>])>>?\s*(?!&|/dev/null|\s|>)\S")
_WORD = re.compile(r"[A-Za-z0-9_@~+./-]+")
# Programs that print and change nothing, beside the ones a failed check does not count for.
_READS = lessons.LOOK_ONLY | set("awk jq tr xargs nl column tac rev comm cmp md5sum sha256sum basename dirname".split())


def _writes(step):
    """Can this step of a shell line change a file? Looking (`grep`, `cat`, `sed -n`) cannot."""
    if _TO_FILE.search(_QUOTED.sub(" ", step)):
        return True
    for parts in lessons._segments(step):
        head = parts[0].rsplit("/", 1)[-1]
        if head == "sed":
            if any(part == "--in-place" or re.match(r"-[A-Za-z]*i", part) for part in parts[1:]):
                return True
        elif head not in _READS:
            return True
    return False


def _shell_breach(matchers, command, project):
    """The forbidden text a shell command would write where the rule applies, or None.

    The command breaks the rule when the text stands in a step that can write
    (`sed -i`, a script, `>`, `tee`) and, for a rule with `paths`, the command
    names a file the rule covers. What the command really does is not known:
    this errs towards stopping, and the person's `allow` lifts it.
    """
    if not isinstance(command, str):
        return None
    paths = matchers.get("paths") or []
    named = [recall.relative(word, project) for word in _WORD.findall(command) if "/" in word or "." in word]
    named = [path for path in named if path]
    if any(path == store_module.FOLDER or path.startswith(store_module.FOLDER + "/") for path in named):
        return None
    if paths and not any(recall.path_matches(pattern, path) for pattern in paths for path in named):
        return None
    for entry in matchers.get("forbid") or []:
        if entry and any(_count(entry, step) and _writes(step) for step in _STEP.split(command)):
            return entry
    return None


def breach(fact, tool, tool_input, project):
    """The entry of the fact that a tool call breaks, or None."""
    matchers = fact.get("matchers") or {}
    if not isinstance(tool_input, dict):
        return None
    if tool == "Bash":
        command = tool_input.get("command")
        if isinstance(command, str):
            for entry in matchers.get("forbid_commands") or []:
                if recall.command_matches(entry, command):
                    return entry
        return _shell_breach(matchers, command, project)
    change = written(tool, tool_input)
    if change is None or not matchers.get("forbid"):
        return None
    path = recall.relative(change[0], project)
    if not path or path == store_module.FOLDER or path.startswith(store_module.FOLDER + "/"):
        return None
    paths = matchers.get("paths") or []
    if paths and not any(recall.path_matches(pattern, path) for pattern in paths):
        return None
    for entry in matchers["forbid"]:
        # An edit that only keeps a line that already had the text adds nothing.
        if entry and _count(entry, change[1]) > _count(entry, change[2]):
            return entry
    return None


def what(tool, tool_input, matched, project):
    """The call in a few words, for a message: the command, or the file and the text."""
    if tool == "Bash":
        command = tool_input.get("command")
        if isinstance(command, str) and isinstance(matched, str) and not recall.command_matches(matched, command):
            return "writing `%s` with the shell command `%s`" % (_clip(matched), _clip(command, 60))
        return "`%s`" % _clip(command)
    change = written(tool, tool_input)
    return "writing `%s` to %s" % (_clip(matched), recall.relative(change[0], project) if change else "a file")


# ---- the pass --------------------------------------------------------------------

def _passes(store, session):
    try:
        found = json.loads(store.read_local(store.session_file(session, PASSES)) or "[]")
    except ValueError:
        found = []
    return [item for item in found if isinstance(item, str)] if isinstance(found, list) else []


def _set_passes(store, session, passes):
    store.write_local(store.session_file(session, PASSES), json.dumps(passes) + "\n")


def phrases(said):
    """[(allow or block, fact id)] the person typed, in order. "do not allow f-…" is not one."""
    normal = typed.normalise(said)
    found = []
    for match in _PHRASE.finditer(normal):
        if _NEGATED.search(normal[:match.start()]):
            continue
        if (match.group(1), match.group(2)) not in found:
            found.append((match.group(1), match.group(2)))
    return found


def typed_phrases(store, session, said):
    """Do what `allow <id>` and `block <id>` in the typed text ask.

    Returns (text for Claude, lines for the person).
    """
    wanted = phrases(said)
    if not wanted:
        return "", []
    with store.locked():   # a pass is not given while a call is using one up
        return _do_phrases(store, session, wanted)


def _do_phrases(store, session, wanted):
    current = dict((fact["fact"], fact) for fact in store.current())
    notes, lines = [], []
    for verb, identity in wanted:
        fact = current.get(identity)
        if fact is None:
            lines.append("no current fact has the id %s; nothing was changed." % identity)
            continue
        name = '"%s" (%s)' % (_clip(fact["text"], 120), identity)
        if not forbids(fact):
            lines.append("%s forbids no command or text, so it can only remind; nothing was changed." % name)
            continue
        if verb == "allow":
            passes = _passes(store, session)
            if identity not in passes:
                store.append("fact.allowed_once", fact=identity, session=session, source="user-quote")
                _set_passes(store, session, passes + [identity])
            lines.append("one call may break %s. After it the rule holds as before." % name)
            notes.append("The person allowed one call that breaks %s. If a call was blocked by it, make that "
                         "one call again now; the pass is used up by the first call that breaks the rule."
                         % name)
        elif blocks(fact):
            lines.append("%s blocks already." % name)
        else:
            store.append("fact.promoted", fact=identity, session=session, source="user-quote")
            lines.append("%s now blocks: a call that breaks it is stopped." % name)
            notes.append("The person set %s to block: a call that breaks it is stopped from now on." % name)
    return ("facts plugin: " + " ".join(notes) if notes else ""), lines


# ---- the decision ------------------------------------------------------------------

def _why(fact):
    return "Why: %s" % " ".join(fact["reason"].split()) if fact.get("reason") else "No reason was recorded."


def deny_reason(fact, done):
    """What Claude is told when a call is stopped."""
    if fact.get("promoted_by"):
        how = "%s set it to block on %s." % (fact["promoted_by"], (fact.get("promoted_on") or "")[:10])
    elif fact.get("last_violation"):
        how = ("It was broken before (last on %s) and a reminder did not keep it, so it blocks now."
               % fact["last_violation"][:10])
    else:
        how = "It is a rule that blocks."
    return "\n".join([
        "Stopped by the facts plugin: %s breaks a rule of this project." % done,
        "Rule: %s (%s)" % (" ".join(fact["text"].split()), fact["fact"]),
        "Added by %s on %s. %s" % (fact.get("author", "unknown"), fact.get("ts", "")[:10], _why(fact)),
        how,
        "Instead: do what the rule says; its sentence names the usual way. Do not reach the same end by "
        "another route, such as a script or another tool.",
        "To lift it: only the person can. They type `allow %s` for one call, or ask to forget the rule to end "
        "it for good. Tell them this and do not make the call again before they do." % fact["fact"],
    ])


def reminder(fact, done):
    """What Claude is told, with the result, when a call broke a rule for the first time."""
    return ("facts plugin: %s broke a rule of this project. It went through this once; the next call that "
            "breaks the rule is stopped.\nRule: %s (%s)\nAdded by %s on %s. %s\nIf the call should not have "
            "run, put right what it did and go on the way the rule says."
            % (done, " ".join(fact["text"].split()), fact["fact"], fact.get("author", "unknown"),
               fact.get("ts", "")[:10], _why(fact)))


class Outcome(object):
    def __init__(self):
        self.deny = ""       # the reason, when the call is stopped
        self.context = ""    # text for Claude when it goes through
        self.lines = []      # lines for the person
        self.facts = []      # the facts Claude was just shown


def decide(store, session, tool, tool_input, breaches):
    """What happens to a tool call that breaks the facts in `breaches`: [(fact, matched entry)]."""
    outcome = Outcome()
    if not breaches:
        return outcome
    passes = _passes(store, session)
    stopped = [(fact, matched) for fact, matched in breaches if blocks(fact) and fact["fact"] not in passes]
    if not stopped:
        # A rule broken once before is promoted by this call, and stops it.
        stopped = [(fact, matched) for fact, matched in breaches
                   if fact.get("violations", 0) >= THRESHOLD - 1 and fact["fact"] not in passes]
        for fact, matched in stopped:
            event = store.append("fact.violated", fact=fact["fact"], session=session, source="system",
                                 tool=tool, matched=matched)
            store.append("fact.promoted", fact=fact["fact"], session=session, source="system")
            fact.setdefault("last_violation", event["ts"])
    if stopped:
        fact, matched = stopped[0]
        done = what(tool, tool_input, matched, store.project)
        outcome.deny = deny_reason(fact, done)
        if len(stopped) > 1:
            outcome.deny += "\nIt also breaks: %s." % "; ".join(
                '"%s" (%s)' % (_clip(other["text"], 120), other["fact"]) for other, _ in stopped[1:])
        outcome.lines.append('stopped %s. It breaks the rule "%s" (%s). To let one call through, type: allow %s'
                             % (done, _clip(fact["text"], 120), fact["fact"], fact["fact"]))
        outcome.facts = [fact for fact, _ in stopped]
        return outcome
    texts = []
    for fact, matched in breaches:
        done = what(tool, tool_input, matched, store.project)
        name = '"%s" (%s)' % (_clip(fact["text"], 120), fact["fact"])
        if fact["fact"] in passes:
            passes = [identity for identity in passes if identity != fact["fact"]]
            _set_passes(store, session, passes)
            texts.append("facts plugin: this call breaks the rule %s. The person allowed it once, and that pass "
                         "is now used up." % name)
            outcome.lines.append("%s went through on your pass for %s. The pass is used up." % (done, name))
        else:
            store.append("fact.violated", fact=fact["fact"], session=session, source="system", tool=tool,
                         matched=matched)
            texts.append(reminder(fact, done))
            outcome.lines.append("%s broke the rule %s. It went through this once; next time it is stopped."
                                 % (done, name))
        outcome.facts.append(fact)
    outcome.context = "\n\n".join(texts)
    return outcome
