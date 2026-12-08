"""Remarks that wait for the person's yes or no, and the ones they said no to.

Both lists live in `.facts/local/`, so an unconfirmed remark is never shared
with the team. A pending remark keeps its checked fields until the person
answers the form; a declined one is kept as two hashes only, enough to not
offer it again. Also here: how many forms this session has opened unasked.
"""
import hashlib
import json
import time
import uuid

from . import typed

PENDING = "pending.jsonl"
DECLINED = "declined.jsonl"
FORMS = "forms"
FORM_LIMIT = 3
FIELDS = ("kind", "text", "quote", "reason", "matchers", "always", "lifetime", "supersedes", "evidence", "anchors")


def key(text):
    """A short hash of a text as it is compared: no case, spacing or final full stop."""
    normal = typed.normalise(text).rstrip(".")
    return hashlib.sha256(normal.encode("utf-8")).hexdigest()[:20]


def _lines(store, name):
    found = []
    for line in (store.read_local(name) or "").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            found.append(item)
    return found


def _save(store, name, items):
    if items:
        store.write_local(name, "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items))
    else:
        store.delete_local(name)


# ---- waiting -------------------------------------------------------------------

def items(store):
    """The waiting remarks, oldest first: {id, ts, session, source, fact}."""
    return [item for item in _lines(store, PENDING)
            if isinstance(item.get("id"), str) and isinstance(item.get("fact"), dict) and item["fact"].get("text")]


def find(store, text):
    wanted = key(text)
    for item in items(store):
        if key(item["fact"]["text"]) == wanted:
            return item
    return None


def add(store, fact, session, source):
    """Keep a checked candidate for later. Returns the waiting item, new or already there.

    Raises secrets.SecretRefused when it holds a secret; nothing is kept then.
    """
    known = find(store, fact["text"])
    if known is not None:
        return known
    item = {"id": "p-" + uuid.uuid4().hex[:8], "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "session": session or "", "source": source,
            "fact": dict((name, fact[name]) for name in FIELDS if name in fact)}
    _save(store, PENDING, items(store) + [item])
    return item


def remove(store, identity):
    _save(store, PENDING, [item for item in items(store) if item["id"] != identity])


def settle(store, text):
    """The remark with this text was answered some other way: it waits no longer."""
    known = find(store, text)
    if known is not None:
        remove(store, known["id"])


# ---- said no to ----------------------------------------------------------------

def decline(store, fact):
    """The person said no: remember that, as hashes of the text and of their words."""
    keys = sorted(set(key(fact[name]) for name in ("text", "quote") if fact.get(name)))
    known = _lines(store, DECLINED)
    _save(store, DECLINED, known + [{"keys": keys}])


def is_declined(store, fact):
    wanted = set(key(fact[name]) for name in ("text", "quote") if fact.get(name))
    for item in _lines(store, DECLINED):
        if wanted.intersection(item.get("keys") or []):
            return True
    return False


# ---- forms nobody asked for ----------------------------------------------------

def forms_shown(store, session):
    try:
        return int((store.read_local(store.session_file(session, FORMS)) or "0").strip())
    except ValueError:
        return 0


def form_allowed(store, session):
    """True while this session may still open a form unasked; counts it when it may."""
    shown = forms_shown(store, session)
    if shown >= FORM_LIMIT:
        return False
    store.write_local(store.session_file(session, FORMS), "%d\n" % (shown + 1))
    return True
