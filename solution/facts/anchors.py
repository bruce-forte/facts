"""Anchors: the places in the code a fact points at, and what became of them.

An anchor is `{path, symbol?, hash, commit?}`. The plugin makes one from every
plain entry of a fact's `paths` (a folder or a file, never a glob), and Claude
may name more in `remember`, with a symbol. Only these are ever judged, never a
name that merely stands in the fact's sentence.

A fact is flagged only when that is sure: the path is not there and git shows
no single place it was renamed to, or the file no longer holds the symbol. A
file whose content changed gives a soft note when the fact is shown, nothing more.
"""
import hashlib
import os
import re

from . import typed

LIMIT = 10
PATH_LENGTH = 300
_FILE_LIMIT = 2 * 1024 * 1024
_GLOB = re.compile(r"[*?\[]")
_NAME = re.compile(r"[A-Za-z0-9_]")

KEPT = "kept by a person"
UPDATED = "updated by a person"
RESTORED = "it is there again"


def _clean(path):
    path = path.strip()
    while path.startswith("./"):
        path = path[2:]
    return path.rstrip("/")


def _relative(path):
    return typed.inside(path) and path.split("/")[0] != ".facts"


def _full(store, path):
    return os.path.join(store.project, path)


def _there(full):
    """Is the path there? A folder with no file in it is not: git does not know it either."""
    if not os.path.isdir(full) or os.path.islink(full):
        return os.path.lexists(full)
    for _, _, names in os.walk(full):
        if names:
            return True
    return False


def _read(full):
    """The bytes of a file, or None when it is too large or cannot be read."""
    try:
        if os.path.getsize(full) > _FILE_LIMIT:
            return None
        with open(full, "rb") as handle:
            data = handle.read(_FILE_LIMIT + 1)   # a device says it has no size
        return None if len(data) > _FILE_LIMIT else data
    except OSError:
        return None


def _digest(store, path):
    full = _full(store, path)
    if os.path.isdir(full):
        # A folder changes all the time: only its name is noted, and it is never compared.
        return hashlib.sha256(("folder:" + path).encode("utf-8")).hexdigest()[:16]
    data = _read(full)
    if data is None:
        return hashlib.sha256(("unread:" + path).encode("utf-8")).hexdigest()[:16]
    return hashlib.sha256(data).hexdigest()[:16]


def has_symbol(store, path, symbol):
    """True or False, or None when the file cannot be judged (too large, unreadable)."""
    data = _read(_full(store, path))
    if data is None:
        return None
    # For `Type.method` only the last name is looked for, as a whole word.
    name = re.split(r"[.#:]+", symbol.strip())[-1] or symbol.strip()
    pattern = re.escape(name)
    if _NAME.match(name[:1]):
        pattern = r"(?<![A-Za-z0-9_])" + pattern
    if _NAME.match(name[-1:]):
        pattern += r"(?![A-Za-z0-9_])"
    return re.search(pattern, data.decode("utf-8", "replace")) is not None


def _head(store):
    return store.git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")


def fresh(store, path, symbol=None):
    """An anchor for a path as it stands now."""
    anchor = {"path": path}
    if symbol:
        anchor["symbol"] = symbol
    anchor["hash"] = _digest(store, path)
    commit = _head(store)
    if commit:
        anchor["commit"] = commit
    return anchor


# ---- when a fact is saved ---------------------------------------------------------

def make(given, paths, store):
    """(the anchors to store, None) or (None, hint).

    `given` is what Claude passed: a list of `{path, symbol?}`. `paths` are the
    fact's path matchers; each plain one that exists becomes an anchor too.
    """
    if store is None:
        return [], None
    wanted = []
    if given is not None:
        if not isinstance(given, list) or not all(isinstance(item, dict) for item in given):
            return None, "anchors must be a list of {path, symbol} objects."
        for item in given:
            path, symbol = item.get("path"), item.get("symbol")
            if not isinstance(path, str) or not _clean(path) or len(path) > PATH_LENGTH:
                return None, "Each anchor needs `path`: a file or folder of the project."
            if symbol is not None and (not isinstance(symbol, str) or len(symbol) > PATH_LENGTH):
                return None, "An anchor's `symbol` must be a name that stands in the file."
            path = _clean(path)
            symbol = symbol.strip() if symbol else None
            if not _relative(path):
                return None, "The anchor path %r must be relative to the top of the project, without `..`." % path
            full = _full(store, path)
            if not _there(full):
                return None, ("The anchor path %r is not in the project now. An anchor names a file or folder "
                              "that exists; leave it out if there is none." % path)
            if symbol:
                if not os.path.isfile(full):
                    return None, "The anchor %r has a symbol, so its path must be a file, not a folder." % path
                if has_symbol(store, path, symbol) is not True:
                    return None, ("The symbol %r was not found in %s. Pass the name exactly as it stands in "
                                  "the file, or leave `symbol` out." % (symbol[:60], path))
            wanted.append((path, symbol))
    for entry in paths or []:
        path = _clean(entry)
        if _GLOB.search(path) or not _relative(path) or not _there(_full(store, path)):
            continue
        if not any(path == known for known, _ in wanted):
            wanted.append((path, None))
    found = []
    for path, symbol in wanted:
        if (path, symbol) not in [(anchor["path"], anchor.get("symbol")) for anchor in found]:
            found.append(fresh(store, path, symbol))
    if len(found) > LIMIT:
        return None, "A fact takes at most %d anchors." % LIMIT
    return found, None


# ---- what became of an anchor -------------------------------------------------------

def gone(store, anchor):
    """Why an anchor no longer holds, in words, or None while it does (or cannot be judged)."""
    path = anchor.get("path") or ""
    if not _relative(path):
        return None
    if not _there(_full(store, path)):
        return "%s is gone" % path
    symbol = anchor.get("symbol")
    if symbol and has_symbol(store, path, symbol) is False:
        return "`%s` is no longer in %s" % (symbol, path)
    return None


def changed(store, anchor):
    """True when the anchored file is there and its content is not what it was."""
    path = anchor.get("path") or ""
    full = _full(store, path)
    if not _relative(path) or not os.path.isfile(full) or anchor.get("origin"):
        return False
    data = _read(full)
    if data is None:
        return False
    return hashlib.sha256(data).hexdigest()[:16] != anchor.get("hash")


def _renames(store, commit):
    """[(old, new)] for the files git sees as renamed between a commit and the working tree."""
    code, output = store.git_run("diff", "--name-status", "-M", "-z", commit, "--")
    if code != 0:
        return []
    parts = output.split("\0")
    found = []
    index = 0
    while index < len(parts):
        status = parts[index]
        if status[:1] in ("R", "C") and index + 2 < len(parts):
            if status[:1] == "R":
                found.append((parts[index + 1], parts[index + 2]))
            index += 3
        else:
            index += 2
    return found


def follow(store, anchor):
    """Where an anchor's path went, when git shows exactly one place; else None."""
    commit = anchor.get("commit")
    if not store.is_commit(commit):   # it goes to git as an argument
        return None
    # The diff starts at the commit the anchor was made at, so it knows the path by its name then.
    old = anchor.get("origin") or anchor.get("path") or ""
    targets = set()
    for before, after in _renames(store, commit):
        if before == old:
            targets.add(after)
        elif before.startswith(old + "/"):
            rest = before[len(old):]
            # Every file of a moved folder must have gone the same way.
            targets.add(after[:-len(rest)] if after.endswith(rest) and len(after) > len(rest) else "")
    if len(targets) != 1:
        return None
    new = targets.pop()
    if not new or new == anchor.get("path") or not _relative(new) or not _there(_full(store, new)):
        return None
    symbol = anchor.get("symbol")
    if symbol and has_symbol(store, new, symbol) is False:
        return None
    return new


def _look(store, session, fact):
    """Judge one fact's anchors and write what was found. Returns (moves, reason, restored)."""
    moves, reasons = [], []
    for anchor in fact.get("anchors") or []:
        why = gone(store, anchor)
        if why is None:
            continue
        new = follow(store, anchor)
        if new is None:
            reasons.append(why)
            continue
        old = anchor["path"]
        store.append("fact.anchor_moved", fact=fact["fact"], session=session or "", source="system",
                     **{"from": old, "to": new})
        moves.append((old, new))
    reason = "; ".join(reasons)[:300]
    restored = False
    if reason and not fact.get("stale"):
        store.append("fact.stale", fact=fact["fact"], session=session or "", source="system", reason=reason)
    elif not reason and fact.get("stale"):
        store.append("fact.unstale", fact=fact["fact"], session=session or "", source="system", reason=RESTORED)
        restored = True
    return moves, reason, restored


def sweep(store, session=""):
    """Look at the anchors of every current fact.

    Returns (moved, stale, restored): [(fact, from, to)] for the renames that
    were followed just now, [(fact, reason)] for every fact that is flagged
    (newly or from before), and the facts whose anchor is there again.
    """
    moved, stale, restored = [], [], []
    for fact in sorted(store.current(), key=lambda item: (item.get("ts", ""), item["fact"])):
        if not fact.get("anchors"):
            continue
        moves, reason, back = _look(store, session, fact)
        moved.extend((fact, old, new) for old, new in moves)
        if reason:
            stale.append((fact, reason))
        if back:
            restored.append(fact)
    if moved or restored:
        now = dict((fact["fact"], fact) for fact in store.current())
        moved = [(now.get(fact["fact"], fact), old, new) for fact, old, new in moved]
        stale = [(now.get(fact["fact"], fact), reason) for fact, reason in stale]
    return moved, stale, restored


def look(store, session, facts):
    """The check before facts are shown. Returns (the facts as they are now, moves).

    A fact whose file changed since it was recorded carries `changed`: the
    paths, for a soft note. Moves are [(fact, from, to)].
    """
    moved, wrote = [], False
    for fact in facts:
        if not fact.get("anchors"):
            continue
        moves, reason, back = _look(store, session, fact)
        if moves or back or (reason and not fact.get("stale")):
            wrote = True
        moved.extend((fact, old, new) for old, new in moves)
    if wrote:
        now = dict((fact["fact"], fact) for fact in store.current())
        facts = [now.get(fact["fact"], fact) for fact in facts]
        moved = [(now.get(fact["fact"], fact), old, new) for fact, old, new in moved]
    shown = []
    for fact in facts:
        paths = [anchor["path"] for anchor in fact.get("anchors") or []
                 if not anchor.get("symbol") and changed(store, anchor)]
        shown.append(dict(fact, changed=paths) if paths and not fact.get("stale") else fact)
    return shown, moved


# ---- the person's answer ---------------------------------------------------------------

def living(store, fact):
    """Fresh anchors for the ones that still hold; the dead ones are left out."""
    return [fresh(store, anchor["path"], anchor.get("symbol")) for anchor in fact.get("anchors") or []
            if _relative(anchor.get("path") or "") and gone(store, anchor) is None]


def dead(store, fact):
    return [anchor for anchor in fact.get("anchors") or [] if gone(store, anchor) is not None]


def new_place(store, path, symbol=None):
    """(the cleaned path, None) when a person's new path can be anchored, else (None, why not)."""
    path = _clean(path or "")
    if not _relative(path):
        return None, "the new path must be relative to the top of the project"
    if not os.path.lexists(_full(store, path)):
        return None, "%s is not in the project" % path
    if symbol and (not os.path.isfile(_full(store, path)) or has_symbol(store, path, symbol) is False):
        return None, "`%s` is not in %s" % (symbol, path)
    return path, None
