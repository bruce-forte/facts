"""The store: `.facts/` in the user's project.

Everything the plugin writes goes through `Store._write`, which runs the secret
check first. Events are also checked against `schema/events.schema.json`. No
other module opens a file for writing. The one file not written that way is the
empty lock file of `Store.locked`.

The log `events.jsonl` is append-only; the current facts are a fold of it.
"""
import contextlib
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid

from . import render
from . import secrets
from . import typed

_HERE = os.path.dirname(os.path.abspath(__file__))
_VENDOR = os.path.join(os.path.dirname(_HERE), "vendor")
SCHEMA_PATH = os.path.join(_HERE, "schema", "events.schema.json")

FOLDER = ".facts"
LOG = "events.jsonl"
FACTS_MD = "FACTS.md"
ERROR_LOG = "local/errors.log"
LOCK = "lock"
LOCK_WAIT = 4.0   # seconds; a hook has ten
# Both files merge by union, so two branches that add facts never conflict.
# FACTS.md is rebuilt from the log at the next session start anyway.
GITATTRIBUTES = "events.jsonl merge=union\nFACTS.md merge=union\n"
GITIGNORE = "local/\n"
# While the folder holds nothing but this checkout's own data, git does not see it at all.
GITIGNORE_LOCAL_ONLY = "*\n"

# The events that end a fact, and the status each leaves it in. An ended fact stays ended.
ENDS = {"fact.retired": "retired", "fact.expired": "expired"}
# The breach, counted over every session, from which a rule is promoted and blocks.
PROMOTE_AT = 2

_SAFE_NAME = re.compile(r"[^A-Za-z0-9_-]")
_ERROR_LOG_LIMIT = 200 * 1024
_validator = None


class InvalidEvent(Exception):
    """An event does not fit the schema. Nothing was written."""


def _validate(event):
    global _validator
    if _validator is None:
        if _VENDOR not in sys.path:
            sys.path.insert(0, _VENDOR)
        import fastjsonschema
        with open(SCHEMA_PATH, encoding="utf-8") as handle:
            _validator = fastjsonschema.compile(json.load(handle))
    try:
        _validator(event)
    except Exception as error:  # fastjsonschema.JsonSchemaValueException
        raise InvalidEvent(getattr(error, "message", None) or error.__class__.__name__)


# The fields the plugin reads from a line of the log, and what each must be. The log is shared: a line
# may come from a merge, a hand edit or another version of the plugin, and one that does not fit is
# skipped, so that it cannot stop every hook of everyone who pulls it.
_TEXT_FIELDS = ("id", "type", "ts", "fact", "session", "author", "branch", "source", "kind", "text", "quote",
                "reason", "tier", "enforcement", "supersedes", "from", "to", "tool", "matched", "check", "failed",
                "passed")
_NEEDED = {"fact.added": ("fact", "kind", "text", "author"), "fact.anchor_moved": ("fact", "from", "to")}
_FACT_ID = re.compile(r"^f-[0-9a-f]{8,32}$")
_COMMIT = re.compile(r"^[0-9a-f]{7,64}$")
TIERS = ("active", "pending")
# What the fold works out for a fact. A line of the log cannot set these.
_DERIVED = ("status", "violations", "promoted", "stale", "stale_reason", "ended", "ended_reason", "last_violation",
            "promoted_by", "promoted_on", "superseded_by", "changed", "back")


class UnreadableLines(Exception):
    """Lines of the log were skipped. Noted in the error log at session start."""


def is_commit(value):
    """Is this a commit id, and nothing git could take for an option?"""
    return isinstance(value, str) and _COMMIT.fullmatch(value) is not None


def _texts(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _anchor(value):
    """An anchor with the parts the plugin can use, or None without a path inside the project."""
    if not isinstance(value, dict) or not isinstance(value.get("path"), str) or not typed.inside(value["path"]):
        return None
    return dict((name, item) for name, item in value.items()
                if isinstance(item, str) and (name != "commit" or is_commit(item)))


def taken(event):
    """A line of the log as the plugin works with it, or None when it cannot.

    Looser than the schema, which is for what we write. A field this version does not know is let
    through, and null stands for a field left out. A known field of the wrong type drops the line.
    Inside `matchers` and `anchors` only the part that cannot be used is dropped, so that a fact
    from a newer version of the plugin stays in sight.
    """
    if not isinstance(event, dict):
        return None
    event = dict((name, value) for name, value in event.items() if value is not None)
    kind = event.get("type")
    if not isinstance(kind, str) or not isinstance(event.get("ts"), str):
        return None
    if any(name in event and not isinstance(event[name], str) for name in _TEXT_FIELDS):
        return None
    if any(not event.get(name) for name in _NEEDED.get(kind, ("fact",) if kind.startswith("fact.") else ())):
        return None
    # The plugin cannot write an event about a fact with another kind of id: such a fact could never be ended.
    if "fact" in event and not _FACT_ID.fullmatch(event["fact"]):
        return None
    if event.get("tier", TIERS[0]) not in TIERS or not isinstance(event.get("always", False), bool):
        return None
    lifetime = event.get("lifetime", {})
    if not isinstance(lifetime, dict) or any(not isinstance(lifetime.get(name, ""), str)
                                             for name in ("type", "value", "path")):
        return None
    if "at" in lifetime and not is_commit(lifetime["at"]):
        event["lifetime"] = dict((name, value) for name, value in lifetime.items() if name != "at")
    if not isinstance(event.get("matchers", {}), dict) or not isinstance(event.get("anchors", []), list) \
            or not _texts(event.get("evidence", [])):
        return None
    if "matchers" in event:
        event["matchers"] = dict((name, entries) for name, entries in event["matchers"].items() if _texts(entries))
    if "anchors" in event:
        event["anchors"] = [anchor for anchor in (_anchor(item) for item in event["anchors"]) if anchor]
    return event


def new_fact_id():
    return "f-" + uuid.uuid4().hex[:8]


def new_event_id():
    return "e-" + uuid.uuid4().hex[:16]


def _move(state, old, new):
    """A followed rename: the anchor and the path matchers under it go to the new place."""
    if not old or not new:
        return
    anchors = [dict(anchor) for anchor in state.get("anchors") or []]
    for anchor in anchors:
        if anchor.get("path") == old:
            # The anchor's commit knows the path by its first name; rename following needs that.
            anchor.setdefault("origin", old)
            anchor["path"] = new
    if anchors:
        state["anchors"] = anchors
    matchers = state.get("matchers") or {}
    if matchers.get("paths"):
        moved = []
        for entry in matchers["paths"]:
            if entry.rstrip("/") == old:
                entry = new + ("/" if entry.endswith("/") else "")
            elif entry.startswith(old + "/"):
                entry = new + entry[len(old):]
            if entry not in moved:
                moved.append(entry)
        state["matchers"] = dict(matchers, paths=moved)


def fold(events):
    """Fold events into facts: {fact id: state}.

    A state is the fields of the fact's `fact.added` event plus `status`
    (active, pending, retired, expired or superseded), `violations`, `promoted`
    (also true from the second violation on) and `stale`.
    The order of lines in the file does not matter: events are
    taken by time, and a fact is set up before anything that refers to it.
    Events of the same second are taken as they stand in the file.
    """
    ordered = sorted(enumerate(events), key=lambda pair: (pair[1].get("ts", ""), pair[0]))
    ordered = [event for _, event in ordered]
    facts = {}
    for event in ordered:
        if event.get("type") == "fact.added":
            state = dict((name, value) for name, value in event.items() if name not in _DERIVED)
            state.update(status=state.get("tier", "active"), violations=0, promoted=False, stale=False)
            facts[event["fact"]] = state
    for event in ordered:
        kind = event.get("type")
        state = facts.get(event.get("fact"))
        if state is None or kind == "fact.added":
            continue
        ended = state["status"] in ENDS.values()
        if kind == "fact.confirmed" and not ended:
            state["status"] = "active"
            for field in ("text", "lifetime", "reason"):
                if field in event:
                    state[field] = event[field]
        elif kind in ENDS and not ended:
            state.update(status=ENDS[kind], ended=event["ts"], ended_reason=event.get("reason"))
        elif kind == "fact.violated":
            state["violations"] += 1
            state["last_violation"] = event["ts"]
        elif kind == "fact.promoted":
            state["promoted"] = True
            if event.get("source") == "user-quote":   # a person typed `block <id>`
                state.update(promoted_by=event.get("author"), promoted_on=event["ts"])
        elif kind == "fact.stale":
            state.update(stale=True, stale_reason=event.get("reason"))
        elif kind == "fact.unstale":
            state["stale"] = False
            if "anchors" in event:   # a person kept or updated the fact: these are its anchors now
                state["anchors"] = [dict(anchor) for anchor in event["anchors"]]
        elif kind == "fact.anchor_moved":
            _move(state, event.get("from"), event.get("to"))
    for state in facts.values():
        # Two branches that each saw one breach merge into two, with no promotion event.
        if state["violations"] >= PROMOTE_AT:
            state["promoted"] = True
    # A replacement counts while it holds. A pending one replaces nothing;
    # retiring the replacement brings the old fact back (the undo), and so does
    # a replacement that ends by itself ("use bun for now" over "we use pnpm").
    for state in sorted(facts.values(), key=lambda item: item["ts"]):
        old = facts.get(state.get("supersedes"))
        if old is not None and old is not state and state["status"] in ("active", "superseded"):
            # Facts that replace each other in a circle: the first one stands, or none could be seen or ended.
            if old["status"] in ("active", "pending") and not _replaced_through(facts, state, old):
                old.update(status="superseded", superseded_by=state["fact"])
    return facts


def _replaced_through(facts, state, old):
    """Was `state` replaced by `old`, directly or through the facts in between?"""
    seen = set()
    while state is not None and state["fact"] not in seen:
        seen.add(state["fact"])
        if state.get("superseded_by") == old["fact"]:
            return True
        state = facts.get(state.get("superseded_by"))
    return False


def _flock(handle, wait):
    """Take the lock on an open file, trying for `wait` seconds. False when it could not be had."""
    try:
        import fcntl
    except ImportError:
        return False
    give_up = time.time() + wait
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            if time.time() >= give_up:
                return False
            time.sleep(0.01)


class Store(object):
    def __init__(self, project_dir, environ=None):
        self.project = os.path.abspath(project_dir)
        self.root = os.path.join(self.project, FOLDER)
        self.environ = os.environ if environ is None else environ
        self._known = None
        self._git = {}
        self.skipped = 0    # lines of the log the last read could not take

    # ---- the one write function -------------------------------------------

    def _write(self, name, text, append=False):
        """Write `text` to `.facts/<name>`. The only place a file with anything in it is written."""
        path = os.path.normpath(os.path.join(self.root, name))
        if not path.startswith(self.root + os.sep):
            raise ValueError("not inside %s: %s" % (FOLDER, name))
        if self._known is None:
            self._known = secrets.known_values(self.project, self.environ)
        secrets.check(text, self._known)
        self._set_up(shared=not os.path.relpath(path, self.root).startswith("local" + os.sep))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._put(path, text, append)
        return path

    def _set_up(self, shared):
        """Before the first file: tell git what to make of the folder."""
        if shared and not os.path.exists(os.path.join(self.root, ".gitattributes")):
            os.makedirs(self.root, exist_ok=True)
            self._put(os.path.join(self.root, ".gitattributes"), GITATTRIBUTES)
            self._put(os.path.join(self.root, ".gitignore"), GITIGNORE)
        elif not shared and not os.path.exists(os.path.join(self.root, ".gitignore")):
            os.makedirs(self.root, exist_ok=True)
            self._put(os.path.join(self.root, ".gitignore"), GITIGNORE_LOCAL_ONLY)

    @contextlib.contextmanager
    def locked(self, wait=LOCK_WAIT):
        """One at a time, for a step that reads `.facts/` and then writes what follows from it.

        Claude Code starts one hook process per tool call, and the calls of a batch run together:
        without this each reads the log before any has written. The lock is for this checkout, and
        the system drops it when the process ends. A step that cannot have it in time runs all the
        same, since the plugin never stops work; that is noted in the error log.
        """
        handle = None
        try:
            self._set_up(shared=False)
            os.makedirs(os.path.join(self.root, "local"), exist_ok=True)
            handle = os.open(os.path.join(self.root, "local", LOCK), os.O_RDWR | os.O_CREAT, 0o666)
            if not _flock(handle, wait):
                self.log_error("lock", OSError("not had in %s seconds; the step ran without it" % wait))
        except OSError:
            pass
        try:
            yield
        finally:
            if handle is not None:
                os.close(handle)

    @staticmethod
    def _put(path, text, append=False):
        if append:
            data = text.encode("utf-8", "replace")   # half of a character pair cannot be written
            handle = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o666)
            try:
                # Two hooks that append at the same time take turns. One that is stuck does not hold
                # the others up for long: the line is then written anyway, whole and at the end.
                _flock(handle, 1.0)
                # A last line that was cut short (a crash, a hand edit, a merge) would swallow this one.
                size = os.fstat(handle).st_size
                if size and os.pread(handle, 1, size - 1) != b"\n":
                    data = b"\n" + data
                # Written whole, at the end of the file as it is now, not through a buffer in pieces.
                while data:
                    data = data[os.write(handle, data):]
            finally:
                os.close(handle)
            return
        temporary = "%s.%s.tmp" % (path, uuid.uuid4().hex[:8])
        try:
            with open(temporary, "w", encoding="utf-8", errors="replace") as handle:
                handle.write(text)
            os.replace(temporary, path)
        except Exception:
            try:
                os.remove(temporary)
            except OSError:
                pass
            raise

    # ---- events -------------------------------------------------------------

    def append(self, type, fact=None, session="", source="system", **fields):
        """Check an event and add it to the log. Returns the event as written.

        Raises InvalidEvent or secrets.SecretRefused; in both cases nothing is written.
        Once the event is in the log nothing is raised: FACTS.md is made from the log, and is
        made again at the next change if it cannot be written now.
        Id, time, author and branch are set here, never by the caller.
        """
        event = {"v": 1, "id": new_event_id(), "type": type}
        if fact is not None:
            event["fact"] = fact
        event.update(ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), session=session or "",
                     author=self.author(), branch=self.branch(), source=source)
        for name in fields:
            if name in event:
                raise InvalidEvent("%s is set by the plugin" % name)
        event.update((name, value) for name, value in fields.items() if value is not None)
        _validate(event)
        if self._known is None:
            self._known = secrets.known_values(self.project, self.environ)
        secrets.check("\n".join(typed.strings(event)), self._known)
        self._write(LOG, json.dumps(event, ensure_ascii=False, sort_keys=False) + "\n", append=True)
        if type.startswith("fact."):
            self.write_facts_md()
        return event

    def events(self):
        """Every event in the log, as `taken` gives it. A line the plugin cannot work with is skipped
        and counted in `self.skipped`; a line that stands twice (both sides of a merge carried it) counts once."""
        result = []
        seen = set()
        self.skipped = 0
        try:
            with open(os.path.join(self.root, LOG), encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    line = line.strip()
                    if not line or line in seen:
                        continue
                    seen.add(line)
                    try:
                        event = taken(json.loads(line))
                    except (ValueError, RecursionError):
                        event = None
                    if event is None:
                        self.skipped += 1
                    else:
                        result.append(event)
        except OSError:
            pass
        return result

    def facts(self):
        return fold(self.events())

    def current(self):
        """The facts that hold now."""
        return [state for state in self.facts().values() if state["status"] == "active"]

    def write_facts_md(self):
        """Rebuild FACTS.md from the log. Writes only when the text changed; True when it did.

        The list is for people to read and is made again at the next change, so what goes wrong
        here is noted in the error log and not raised. Only when that cannot be written either
        (the folder is read-only) is it raised, so that the person is told.
        """
        if not os.path.exists(os.path.join(self.root, LOG)):
            return False
        try:
            text = render.facts_md(self.current())
            if self._read(FACTS_MD) == text:
                return False
            self._write(FACTS_MD, text)
            return True
        except Exception as error:
            try:
                self.log_error("FACTS.md", error)
            except Exception:
                raise error
            return False

    # ---- this checkout only: .facts/local/ ----------------------------------

    def write_local(self, name, text, append=False):
        return self._write(os.path.join("local", name), text, append)

    def read_local(self, name):
        return self._read(os.path.join("local", name))

    def read_json(self, name, kind=dict):
        """A JSON file under local/ as a `kind` (dict or list): an empty one when the file is
        missing, damaged or holds something else."""
        try:
            found = json.loads(self.read_local(name) or "")
        except (ValueError, RecursionError):
            return kind()
        return found if isinstance(found, kind) else kind()

    def read_records(self, name):
        """The JSON objects of a file under local/ that holds one per line. Other lines are skipped."""
        found = []
        for line in (self.read_local(name) or "").splitlines():
            try:
                item = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(item, dict):
                found.append(item)
        return found

    def delete_local(self, name):
        """Remove a file under local/, if it is there."""
        path = os.path.normpath(os.path.join(self.root, "local", name))
        if not path.startswith(os.path.join(self.root, "local") + os.sep):
            raise ValueError("not inside %s/local: %s" % (FOLDER, name))
        try:
            os.remove(path)
        except OSError:
            pass

    def _read(self, name):
        try:
            with open(os.path.join(self.root, name), encoding="utf-8", errors="replace") as handle:
                return handle.read()
        except OSError:
            return None

    @staticmethod
    def _session_name(session):
        return _SAFE_NAME.sub("_", session or "")[:100] or "unknown"

    safe_name = _session_name

    def session_files(self, name):
        """[(session folder name, text)] for every session that has the file `name`."""
        folder = os.path.join(self.root, "local", "session")
        found = []
        try:
            sessions = sorted(os.listdir(folder))
        except OSError:
            return found
        for session in sessions:
            text = self._read(os.path.join("local", "session", session, name))
            if text is not None:
                found.append((session, text))
        return found

    def clear_session_files(self, session, prefix):
        """Delete the session's files whose name starts with `prefix`."""
        folder = os.path.join(self.root, "local", "session", self._session_name(session))
        try:
            names = os.listdir(folder)
        except OSError:
            return
        for name in names:
            if name.startswith(prefix):
                try:
                    os.remove(os.path.join(folder, name))
                except OSError:
                    pass

    def remove_if_unused(self):
        """Take `.facts/` away again when it never came to hold anything.

        A session in which nothing was remembered leaves no trace: no log, and
        nothing under local/ but empty folders.
        """
        if os.path.exists(os.path.join(self.root, LOG)) or os.path.exists(os.path.join(self.root, FACTS_MD)):
            return False
        for folder, _, files in os.walk(os.path.join(self.root, "local")):
            if files and (folder, files) != (os.path.join(self.root, "local"), [LOCK]):
                return False
        try:
            if sorted(os.listdir(self.root)) not in ([".gitignore"], [".gitignore", "local"]):
                return False
        except OSError:
            return False
        shutil.rmtree(self.root, ignore_errors=True)
        return True

    def session_file(self, session, name):
        """Name, under local/, of a file that lives only as long as the session."""
        return os.path.join("session", self._session_name(session), name)

    def clear_sessions(self, keep=None):
        """Delete session data: every session's, or all but the session `keep`."""
        folder = os.path.join(self.root, "local", "session")
        try:
            names = os.listdir(folder)
        except OSError:
            return
        for name in names:
            if keep is None or name != self._session_name(keep):
                shutil.rmtree(os.path.join(folder, name), ignore_errors=True)

    def end_session(self, session):
        shutil.rmtree(os.path.join(self.root, "local", "session", self._session_name(session)),
                      ignore_errors=True)

    def first_warning(self, session):
        """True the first time it is called in a session: the plugin warns once."""
        name = self.session_file(session, "warned")
        if self.read_local(name) is not None:
            return False
        self.write_local(name, "1\n")
        return True

    def log_error(self, where, error):
        """Add one line to the error log. The message is dropped if it holds a secret."""
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        kind = error.__class__.__name__
        message = " ".join(str(error).split())[:500]
        try:
            if os.path.getsize(os.path.join(self.root, ERROR_LOG)) > _ERROR_LOG_LIMIT:
                self._write(ERROR_LOG, "")
        except OSError:
            pass
        try:
            self._write(ERROR_LOG, "%s %s %s: %s\n" % (stamp, where, kind, message), append=True)
        except secrets.SecretRefused:
            self._write(ERROR_LOG, "%s %s %s\n" % (stamp, where, kind), append=True)

    # ---- who and where --------------------------------------------------------

    def git_run(self, *arguments):
        """(exit code, output) of a git command in the project; the code is None when git did not run."""
        if arguments not in self._git:
            try:
                done = subprocess.run(("git",) + arguments, cwd=self.project, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, timeout=3, universal_newlines=True)
                self._git[arguments] = (done.returncode, done.stdout.strip())
            except (OSError, subprocess.SubprocessError):
                self._git[arguments] = (None, "")
        return self._git[arguments]

    def _git_output(self, *arguments):
        code, output = self.git_run(*arguments)
        return output if code == 0 else ""

    git = _git_output
    is_commit = staticmethod(is_commit)

    def files(self, limit=50000):
        """Project-relative paths of the project's files: git's list, else a walk."""
        if "files" not in self._git:
            listed = self._git_output("ls-files", "-co", "--exclude-standard")
            if listed:
                found = listed.splitlines()[:limit]
            else:
                found = []
                for folder, folders, names in os.walk(self.project):
                    folders[:] = [name for name in folders
                                  if name not in (".git", FOLDER, "node_modules", "__pycache__", ".venv")]
                    for name in names:
                        found.append(os.path.relpath(os.path.join(folder, name), self.project).replace(os.sep, "/"))
                    if len(found) >= limit:
                        break
            self._git["files"] = found
        return self._git["files"]

    def author(self):
        """`git config user.name`, else the OS user name. Never an email."""
        for name in (self._git_output("config", "user.name"), _os_user()):
            name = " ".join(name.split())[:100]
            if name and "@" not in name:
                return name
        return "unknown"

    def branch(self):
        """The current branch; empty outside git or on a detached head."""
        return self._git_output("symbolic-ref", "--quiet", "--short", "HEAD")[:300]


def _os_user():
    try:
        return getpass.getuser()
    except Exception:
        return ""
