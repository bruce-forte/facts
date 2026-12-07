"""How long a fact holds, and the sweep that ends the ones whose time has come.

A lifetime is `{"type": ..., "value": ...}`. Claude proposes it in `remember`;
`check` validates it against the project as it is now, and `met` says at each
session start whether the end has come. A fact is ended only when that is
sure: when the plugin cannot tell, the fact holds, or the person is asked.
"""
import datetime
import json
import os
import re

TEMPORARY = ("today", "tonight", "tomorrow", "for now", "for the moment", "for the time being", "right now",
             "this week", "this sprint", "this session", "temporarily", "temporary", "until", "till",
             "waiting on", "waiting for", "while we", "in the meantime", "meanwhile", "just this once",
             "this time", "for this task", "for this pr")
# These open a condition ("until the branch is merged"), and can also stand in a
# rule that lasts ("never merge until CI is green"). The others only say "not for good".
CONDITIONAL = ("until", "till", "waiting on", "waiting for", "while we")


def _any_of(words):
    return re.compile(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(re.escape(word) for word in words))


_TEMPORARY = _any_of(TEMPORARY)
_CONDITIONAL = _any_of(CONDITIONAL)

TYPES = ("permanent", "session", "until-date", "until-branch-merged", "until-branch-deleted", "until-path-gone",
         "until-text-gone", "ask")
PERMANENT = {"type": "permanent"}
SESSION = {"type": "session"}
ASKED = "asked.json"

_BRANCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@+-]*$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_FILE_LIMIT = 2 * 1024 * 1024
_WALK_LIMIT = 5000
_NO_BRANCH = ("No branch named %r is in this checkout, local or remote-tracking. Use the exact branch name. If "
              "the plugin cannot see the branch, pass lifetime {type: ask, value: <the condition in words>}.")
_NO_GIT = ("This project is not a git repository, so the plugin cannot watch a branch. Pass lifetime "
           "{type: ask, value: <the condition in words>} instead.")


def temporary_word(normalised_text):
    """The first temporary marker in a normalised text, or None."""
    found = _TEMPORARY.search(normalised_text)
    return found.group(0) if found else None


def condition_word(normalised_text):
    """The first marker that opens a condition ("until"), or None."""
    found = _CONDITIONAL.search(normalised_text)
    return found.group(0) if found else None


def describe(lifetime):
    """A lifetime in words, to follow "holds" or "remembered"."""
    lifetime = lifetime if isinstance(lifetime, dict) else PERMANENT
    kind, value = lifetime.get("type", "permanent"), lifetime.get("value", "")
    if kind == "session":
        return "for this session only"
    if kind == "until-date":
        return "until %s" % value
    if kind == "until-branch-merged":
        return "until the branch %s is merged" % value
    if kind == "until-branch-deleted":
        return "until the branch %s is deleted" % value
    if kind == "until-path-gone":
        return "until %s is gone" % value
    if kind == "until-text-gone":
        return 'until "%s" is gone from %s' % (value, lifetime.get("path") or "the project")
    if kind == "ask":
        return "until %s" % value
    return "for good"


def choices(lifetime, limit=80):
    """What the form offers under "Holds": [(label, lifetime)], the proposed one included."""
    found = [PERMANENT, SESSION]
    if isinstance(lifetime, dict) and lifetime.get("type") not in ("permanent", "session", None):
        found.append(lifetime)
    result = []
    for item in found:
        label = describe(item)
        result.append((label if len(label) <= limit else label[:limit - 1] + u"…", dict(item)))
    return result


def label(lifetime):
    for text, item in choices(lifetime):
        if item == lifetime:
            return text
    return describe(PERMANENT)


# ---- the project as it is now ---------------------------------------------------

def _today():
    return datetime.date.today().isoformat()


def _in_git(store):
    return bool(store.git("rev-parse", "--git-dir"))


def _ref_exists(store, ref):
    return store.git_run("show-ref", "--verify", "--quiet", ref)[0] == 0


def _branch_ref(store, name):
    """The ref of a branch, local first, else remote-tracking; None when there is none."""
    if _ref_exists(store, "refs/heads/" + name):
        return "refs/heads/" + name
    found = store.git("for-each-ref", "--format=%(refname)", "refs/remotes/*/" + name).split()
    return found[0] if found else None


def _branch_surely_gone(store, name):
    if store.git_run("show-ref", "--verify", "--quiet", "refs/heads/" + name)[0] != 1:
        return False
    code, output = store.git_run("for-each-ref", "--format=%(refname)", "refs/remotes/*/" + name)
    return code == 0 and not output


def _targets(store, name, saved_on=""):
    """The refs a branch counts as merged into: the project's main line."""
    names = []
    head = store.git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if head.startswith("origin/"):
        names.append(head[len("origin/"):])
    names.extend(["main", "master"])
    if saved_on and _BRANCH.match(saved_on):
        names.append(saved_on)
    refs = []
    for other in names:
        if other == name:
            continue
        for ref in ("refs/heads/" + other, "refs/remotes/origin/" + other):
            if ref not in refs and _ref_exists(store, ref):
                refs.append(ref)
    return refs


def _tip(store, ref):
    return store.git("rev-parse", "--verify", "--quiet", ref + "^{commit}")


def _inside(store, commit, targets):
    """The first target that holds the commit, or None."""
    for target in targets:
        if store.git_run("merge-base", "--is-ancestor", commit, target)[0] == 0:
            return target
    return None


def _short(ref):
    for prefix in ("refs/heads/", "refs/remotes/"):
        if ref.startswith(prefix):
            return ref[len(prefix):]
    return ref


def _relative(path):
    return bool(path) and not path.startswith(("/", "~", "-")) and ".." not in path.split("/")


def _text_present(store, text, path=None):
    """True or False, or None when it cannot be told."""
    if path:
        full = os.path.join(store.project, path)
        if not os.path.lexists(full):
            return False
        if os.path.isfile(full):
            return _in_file(full, text)
    if _in_git(store):
        code = store.git_run("grep", "-F", "-q", "-I", "--untracked", "-e", text, "--", path or ".",
                             ":(exclude).facts")[0]
        return {0: True, 1: False}.get(code)
    prefix = path.rstrip("/") + "/" if path else ""
    names = [name for name in store.files() if name.startswith(prefix)]
    if len(names) > _WALK_LIMIT:
        return None
    unsure = False
    for name in names:
        found = _in_file(os.path.join(store.project, name), text)
        if found:
            return True
        unsure = unsure or found is None
    return None if unsure else False


def _in_file(full, text):
    try:
        if os.path.getsize(full) > _FILE_LIMIT:
            return None
        with open(full, encoding="utf-8", errors="replace") as handle:
            return text in handle.read()
    except OSError:
        return None


# ---- when a fact is saved ---------------------------------------------------------

def check(given, store=None, today=None):
    """(lifetime as it is stored, None) or (None, hint). Nothing given is permanent.

    With a store, the condition must be one the plugin can watch from now on:
    the branch, the path or the text is there today.
    """
    if given is None:
        return dict(PERMANENT), None
    if not isinstance(given, dict) or given.get("type") not in TYPES:
        return None, "lifetime must be an object with `type`, one of: %s." % ", ".join(TYPES)
    kind = given["type"]
    if kind in ("permanent", "session"):
        return {"type": kind}, None
    value = given.get("value")
    value = value.strip() if isinstance(value, str) else ""
    if not value or len(value) > 300 or "\n" in value:
        return None, "lifetime of type %s needs `value`: one line of at most 300 characters." % kind
    if kind == "until-date":
        try:
            if not _DATE.match(value):
                raise ValueError(value)
            datetime.date(*[int(part) for part in value.split("-")])
        except ValueError:
            return None, "lifetime until-date needs a real date as YYYY-MM-DD; %r is not one." % value[:40]
        if value < (today or _today()):
            return None, "The date %s has passed already, so the fact would end at once. It was not saved." % value
        return {"type": kind, "value": value}, None
    if kind in ("until-branch-merged", "until-branch-deleted"):
        if not _BRANCH.match(value):
            return None, "%r is not a branch name. Pass the name alone, such as `redesign`." % value[:60]
        stored = {"type": kind, "value": value}
        if store is None:
            return stored, None
        if not _in_git(store):
            return None, _NO_GIT
        ref = _branch_ref(store, value)
        if ref is None:
            return None, _NO_BRANCH % value
        if kind == "until-branch-merged":
            targets = _targets(store, value, store.branch())
            if not targets:
                return None, ("The plugin found no main branch that %r could be merged into. Pass lifetime "
                              "{type: ask, value: <the condition in words>} instead." % value)
            tip = _tip(store, ref)
            if tip:
                stored["at"] = tip
                if _inside(store, tip, targets):
                    # Nothing of its own yet: it counts as merged once it has moved and is back in.
                    stored["new"] = True
        return stored, None
    if kind == "until-path-gone":
        value = value.rstrip("/") or value
        if not _relative(value):
            return None, "lifetime until-path-gone needs a path relative to the top of the project, without `..`."
        if store is not None and not os.path.lexists(os.path.join(store.project, value)):
            return None, "The path %r is not in the project now, so the fact would end at once. Check the path." % value
        return {"type": kind, "value": value}, None
    if kind == "until-text-gone":
        stored = {"type": kind, "value": value}
        path = given.get("path")
        if path is not None:
            path = path.strip().rstrip("/") if isinstance(path, str) else ""
            if not _relative(path) or len(path) > 300:
                return None, "lifetime.path must be relative to the top of the project, without `..`."
            stored["path"] = path
        if len(value) < 3:
            return None, "lifetime until-text-gone needs the exact text to look for, at least 3 characters."
        if store is not None and _text_present(store, value, stored.get("path")) is not True:
            return None, ("The text %r was not found in %s now, so the fact would end at once. Pass the exact "
                          "text as it stands in the code." % (value[:60], stored.get("path") or "the project"))
        return stored, None
    return {"type": "ask", "value": value}, None


# ---- at session start ---------------------------------------------------------------

def met(fact, store, session="", source=None, today=None):
    """Has the end of a fact come? ("met", why), ("ask", the question) or ("holds", None)."""
    lifetime = fact.get("lifetime") or PERMANENT
    kind, value = lifetime.get("type", "permanent"), lifetime.get("value", "")
    if kind == "session":
        # A resumed or compacted conversation is the same session, whatever its id says.
        if source not in ("resume", "compact") and fact.get("session", "") != (session or ""):
            return "met", "it was for one session"
    elif kind == "until-date":
        if _DATE.match(value) and value < (today or _today()):
            return "met", "the date %s has passed" % value
    elif kind == "until-branch-merged":
        if not _BRANCH.match(value) or not _in_git(store):
            return "ask", "has the branch %s been merged?" % value
        targets = _targets(store, value, fact.get("branch", ""))
        ref = _branch_ref(store, value)
        at = lifetime.get("at")
        if at and not lifetime.get("new"):
            target = _inside(store, at, targets)
            if target:
                return "met", "the branch %s was merged into %s" % (value, _short(target))
        if ref is None:
            if _branch_surely_gone(store, value):
                return "ask", "the branch %s is no longer here; was it merged?" % value
            return "holds", None
        tip = _tip(store, ref)
        if tip and not (lifetime.get("new") and tip == at):
            target = _inside(store, tip, targets)
            if target:
                return "met", "the branch %s was merged into %s" % (value, _short(target))
    elif kind == "until-branch-deleted":
        if not _BRANCH.match(value) or not _in_git(store):
            return "ask", "has the branch %s been deleted?" % value
        if _branch_surely_gone(store, value):
            return "met", "the branch %s was deleted" % value
    elif kind == "until-path-gone":
        if _relative(value) and not os.path.lexists(os.path.join(store.project, value)):
            return "met", "%s is gone" % value
    elif kind == "until-text-gone":
        if _text_present(store, value, lifetime.get("path")) is False:
            return "met", '"%s" is gone from %s' % (value, lifetime.get("path") or "the project")
    elif kind == "ask":
        return "ask", "has this happened: %s?" % value
    return "holds", None


def sweep(store, session="", source=None, today=None):
    """End the current facts whose condition is met.

    Returns (ended, questions): [(fact, why)] for the facts that were ended just
    now, and [(fact, question)] for those only the person can answer for. An
    ended fact that had replaced another carries it as `back` when it holds again.
    """
    ended, questions = [], []
    done = set()
    # A fact that ends may bring back the fact it had replaced, whose own end may have come: look again.
    for _ in range(5):
        fresh = [fact for fact in store.current() if fact["fact"] not in done]
        if not fresh:
            break
        for fact in sorted(fresh, key=lambda item: (item.get("ts", ""), item["fact"])):
            done.add(fact["fact"])
            if (fact.get("lifetime") or PERMANENT).get("type", "permanent") == "permanent":
                continue
            state, text = met(fact, store, session, source, today)
            if state == "met":
                store.append("fact.expired", fact=fact["fact"], session=session or "", source="system",
                             reason=text[:300])
                ended.append((fact, text))
            elif state == "ask":
                questions.append((fact, text))
    if ended:
        facts = store.facts()
        for fact, _ in ended:
            old = facts.get(fact.get("supersedes"))
            if old is not None and old["status"] == "active":
                fact["back"] = old
    return ended, questions


def due(store, questions, today=None):
    """The questions not yet put to the person today; they are noted as asked."""
    today = today or _today()
    try:
        asked = json.loads(store.read_local(ASKED) or "{}")
    except ValueError:
        asked = {}
    if not isinstance(asked, dict):
        asked = {}
    found = [(fact, question) for fact, question in questions if asked.get(fact["fact"]) != today]
    if found:
        # Only the facts still in question are kept, so the note does not grow.
        kept = dict((fact["fact"], asked.get(fact["fact"])) for fact, _ in questions if asked.get(fact["fact"]))
        kept.update((fact["fact"], today) for fact, _ in found)
        store.write_local(ASKED, json.dumps(kept, sort_keys=True) + "\n")
    return found
