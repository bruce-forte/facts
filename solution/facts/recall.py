"""Recall: which facts match an event, in what order, and which were shown already.

No model call: a fact matches through its matchers (paths, commands, keywords)
or through words it shares with the typed text.
"""
import os
import re

from . import typed

# How many facts one event may bring up.
BUDGET = {"SessionStart": 10, "UserPromptSubmit": 2, "PreToolUse": 2}
MATCHER_HIT = 4
KEYWORD_HIT = 3
BODY_WORD = 1
MINIMUM = 3

FILE_TOOLS = {"Read": "file_path", "Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path",
              "NotebookEdit": "notebook_path", "Grep": "path", "Glob": "path"}

_WORD = re.compile(r"[a-z0-9][a-z0-9_+#-]*")
_PATHISH = re.compile(r"[A-Za-z0-9_.@~+-]*[/.][A-Za-z0-9_.@/+-]*")
_SEGMENT = re.compile(r"&&|\|\||[;|\n&]")
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=\S*$")
_PREFIXES = {"sudo", "env", "time", "nice", "nohup", "command", "exec", "npx", "then", "do", "else", "("}

STOP = set("""
a an and are as at be been but by can could did do does for from had has have how if in into is it its
may more most no nor not of on or our out over should so some than that the their them then there these
they this those to too under up use used uses using was we were what when where which while who why will
with would you your all any also only one two new old get got put set let make made need needs want
""".split())


def words(text):
    """Content words of a text: lower case, three letters or more, no filler."""
    found = []
    for word in _WORD.findall(typed.normalise(text)):
        word = word.strip("-_+#")
        if len(word) >= 3 and word not in STOP and word not in found:
            found.append(word)
    return found


def same_word(one, other):
    """`install` and `installing` are the same word; `api` and `apiary` are not."""
    if one == other:
        return True
    short, long = sorted((one, other), key=len)
    return len(short) >= 4 and long.startswith(short) and len(long) - len(short) <= 3


def shared_words(one, other):
    return [word for word in one if any(same_word(word, candidate) for candidate in other)]


# ---- paths -----------------------------------------------------------------

def _glob_regex(pattern):
    out = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
            continue
        if pattern.startswith("**", index):
            out.append(".*")
            index += 2
            continue
        if char == "*":
            out.append("[^/]*")
        elif char == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(char))
        index += 1
    return "".join(out)


def path_matches(pattern, path):
    """Does a project-relative `path` fall under the glob `pattern`?

    `api/` and `api` cover everything below that folder; `api/**` and
    `api/*.ts` are globs from the top of the project; a pattern without a
    slash, such as `*.sql`, matches that name at any depth.
    """
    pattern = pattern.strip()
    path = path.strip()
    while path.startswith("./"):
        path = path[2:]
    if not pattern or not path:
        return False
    folder = pattern.rstrip("/")
    if pattern.endswith("/") or not any(char in folder for char in "*?"):
        if path == folder or path.startswith(folder + "/"):
            return True
    regex = _glob_regex(folder)
    if "/" not in folder:
        regex = "(?:.*/)?" + regex
    return re.match("^%s(?:/.*)?$" % regex, path) is not None


def relative(path, project):
    """A tool's path as a project-relative one, or None when it is outside the project."""
    if not isinstance(path, str) or not path.strip():
        return None
    path = os.path.expanduser(path.strip())
    if not os.path.isabs(path):
        path = os.path.join(project, path)
    path = os.path.normpath(path)
    project = os.path.normpath(project)
    if path == project:
        return None
    if not path.startswith(project + os.sep):
        real = os.path.realpath(path)
        project = os.path.realpath(project)
        if not real.startswith(project + os.sep):
            return None
        path = real
    return path[len(project) + 1:].replace(os.sep, "/")


def paths_in(text, project):
    """Things in a text that look like project paths (`api/users.ts`, `src/`)."""
    found = []
    for token in _PATHISH.findall(text or ""):
        token = token.strip(".,:;")
        if "/" not in token and "." not in token.strip("."):
            continue
        path = relative(token, project) if token.startswith(("/", "~")) else os.path.normpath(token).replace(os.sep, "/")
        if path and not path.startswith("..") and path not in found:
            found.append(path)
    return found


# ---- commands ----------------------------------------------------------------

def command_matches(pattern, command):
    """Is `pattern` the start of one of the commands in a shell line?

    `npm` matches `npm install`, `cd web && npm ci` and `CI=1 npm test`, and
    not `pnpm install`. A pattern with `*` is a glob over one whole command.
    """
    pattern = " ".join((pattern or "").split())
    if not pattern:
        return False
    glob = None
    if "*" in pattern:
        glob = re.compile("^%s$" % ".*".join(re.escape(part) for part in pattern.split("*")))
    for segment in _SEGMENT.split(command or ""):
        parts = segment.split()
        while parts and (parts[0] in _PREFIXES or _ASSIGNMENT.match(parts[0])):
            parts.pop(0)
        if not parts:
            continue
        parts[0] = parts[0].rsplit("/", 1)[-1]
        line = " ".join(parts)
        if glob is not None:
            if glob.match(line):
                return True
        elif line == pattern or line.startswith(pattern + " "):
            return True
    return False


# ---- scoring -----------------------------------------------------------------

def _matchers(fact, name):
    return (fact.get("matchers") or {}).get(name) or []


def _keyword_hits(fact, text_words, text):
    hits = 0
    for keyword in _matchers(fact, "keywords"):
        keyword_words = words(keyword) or typed.normalise(keyword).split()
        if len(keyword_words) > 1:
            hits += 1 if typed.normalise(keyword) in text else 0
        elif keyword_words and any(same_word(keyword_words[0], word) for word in text_words):
            hits += 1
    return hits


def score_prompt(fact, text, project):
    """How strongly a fact matches the typed text of a prompt."""
    normal = typed.normalise(text)
    text_words = words(text)
    score = 0
    mentioned = paths_in(text, project)
    if any(path_matches(pattern, path) for pattern in _matchers(fact, "paths") for path in mentioned):
        score += MATCHER_HIT
    score += KEYWORD_HIT * _keyword_hits(fact, text_words, normal)
    # The command a rule is about, named in the request ("add it with npm").
    for pattern in _matchers(fact, "commands"):
        head = typed.normalise(pattern).replace("*", " ").split()
        if head and re.search(r"(?<![a-z0-9_-])%s(?![a-z0-9_-])" % re.escape(head[0]), normal):
            score += KEYWORD_HIT
            break
    score += BODY_WORD * len(shared_words(words(fact.get("text", "")), text_words))
    return score


def score_tool(fact, tool, tool_input, project):
    """How strongly a fact matches a tool call: the file it touches or the command it runs."""
    if not isinstance(tool_input, dict):
        return 0
    score = 0
    touched = []
    if tool in FILE_TOOLS:
        path = relative(tool_input.get(FILE_TOOLS[tool]), project)
        if path:
            touched.append(path)
    elif tool == "Bash":
        command = tool_input.get("command")
        if not isinstance(command, str):
            return 0
        if any(command_matches(pattern, command) for pattern in _matchers(fact, "commands")):
            score += MATCHER_HIT
        touched = paths_in(command, project)
        score += KEYWORD_HIT * _keyword_hits(fact, words(command), typed.normalise(command))
    if any(path_matches(pattern, path) for pattern in _matchers(fact, "paths") for path in touched):
        score += MATCHER_HIT
    return score


def rank(scored):
    """[(score, fact)] -> facts at or above the minimum, best first.

    Ties go to hard rules, then to newer facts.
    """
    kept = [(score, fact) for score, fact in scored if score >= MINIMUM]
    kept.sort(key=lambda pair: pair[1].get("ts", ""), reverse=True)
    kept.sort(key=lambda pair: (pair[0], _hard(pair[1])), reverse=True)
    return [fact for _, fact in kept]


def _hard(fact):
    return 1 if fact.get("enforcement") == "block" or fact.get("promoted") else 0


# ---- once per session ----------------------------------------------------------

def _seen_file(store, session, agent=None):
    return store.session_file(session, "recalled" + ("-" + store.safe_name(agent) if agent else ""))


def seen(store, session, agent=None):
    """Ids of the facts already shown in this session."""
    return set((store.read_local(_seen_file(store, session, agent)) or "").split())


def mark_seen(store, session, facts, agent=None):
    if facts:
        store.write_local(_seen_file(store, session, agent),
                          "".join("%s\n" % fact["fact"] for fact in facts), append=True)


def forget_seen(store, session):
    """After compaction the earlier text is gone from Claude's view: start over."""
    store.clear_session_files(session, "recalled")
