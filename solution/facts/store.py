"""The store: `.facts/` in the user's project.

Everything the plugin writes goes through `Store._write`, which runs the secret
check first. Events are also checked against `schema/events.schema.json`. No
other module opens a file for writing.

The log `events.jsonl` is append-only; the current facts are a fold of it.
"""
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

_HERE = os.path.dirname(os.path.abspath(__file__))
_VENDOR = os.path.join(os.path.dirname(_HERE), "vendor")
SCHEMA_PATH = os.path.join(_HERE, "schema", "events.schema.json")

FOLDER = ".facts"
LOG = "events.jsonl"
FACTS_MD = "FACTS.md"
ERROR_LOG = "local/errors.log"
# Both files merge by union, so two branches that add facts never conflict.
# FACTS.md is rebuilt from the log at the next session start anyway.
GITATTRIBUTES = "events.jsonl merge=union\nFACTS.md merge=union\n"
GITIGNORE = "local/\n"
# While the folder holds nothing but this checkout's own data, git does not see it at all.
GITIGNORE_LOCAL_ONLY = "*\n"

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


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            for text in _strings(item):
                yield text
    elif isinstance(value, list):
        for item in value:
            for text in _strings(item):
                yield text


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
    """
    ordered = sorted(enumerate(events), key=lambda pair: (pair[1].get("ts", ""), pair[0]))
    ordered = [event for _, event in ordered]
    facts = {}
    for event in ordered:
        if event.get("type") == "fact.added":
            state = dict(event)
            state.update(status=state.get("tier", "active"), violations=0, promoted=False, stale=False)
            facts[event["fact"]] = state
    for event in ordered:
        kind = event.get("type")
        state = facts.get(event.get("fact"))
        if state is None or kind == "fact.added":
            continue
        ended = state["status"] in ("retired", "expired")
        if kind == "fact.confirmed" and not ended:
            state["status"] = "active"
            for field in ("text", "lifetime", "reason"):
                if field in event:
                    state[field] = event[field]
        elif kind == "fact.retired" and not ended:
            state.update(status="retired", ended=event["ts"], ended_reason=event.get("reason"))
        elif kind == "fact.expired" and not ended:
            state.update(status="expired", ended=event["ts"], ended_reason=event.get("reason"))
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
        if state["violations"] >= 2:
            state["promoted"] = True
    # A replacement counts while it holds. A pending one replaces nothing;
    # retiring the replacement brings the old fact back (the undo), and so does
    # a replacement that ends by itself ("use bun for now" over "we use pnpm").
    for state in sorted(facts.values(), key=lambda item: item["ts"]):
        old = facts.get(state.get("supersedes"))
        if old is not None and old is not state and state["status"] in ("active", "superseded"):
            if old["status"] in ("active", "pending"):
                old.update(status="superseded", superseded_by=state["fact"])
    return facts


class Store(object):
    def __init__(self, project_dir, environ=None):
        self.project = os.path.abspath(project_dir)
        self.root = os.path.join(self.project, FOLDER)
        self.environ = os.environ if environ is None else environ
        self._known = None
        self._git = {}

    # ---- the one write function -------------------------------------------

    def _write(self, name, text, append=False):
        """Write `text` to `.facts/<name>`. The only place a file is opened for writing."""
        path = os.path.normpath(os.path.join(self.root, name))
        if not path.startswith(self.root + os.sep):
            raise ValueError("not inside %s: %s" % (FOLDER, name))
        if self._known is None:
            self._known = secrets.known_values(self.project, self.environ)
        secrets.check(text, self._known)
        shared = not os.path.relpath(path, self.root).startswith("local" + os.sep)
        if shared and not os.path.exists(os.path.join(self.root, ".gitattributes")):
            os.makedirs(self.root, exist_ok=True)
            self._put(os.path.join(self.root, ".gitattributes"), GITATTRIBUTES)
            self._put(os.path.join(self.root, ".gitignore"), GITIGNORE)
        elif not shared and not os.path.exists(os.path.join(self.root, ".gitignore")):
            os.makedirs(self.root, exist_ok=True)
            self._put(os.path.join(self.root, ".gitignore"), GITIGNORE_LOCAL_ONLY)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._put(path, text, append)
        return path

    @staticmethod
    def _put(path, text, append=False):
        if append:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(text)
            return
        temporary = "%s.%s.tmp" % (path, uuid.uuid4().hex[:8])
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temporary, path)

    # ---- events -------------------------------------------------------------

    def append(self, type, fact=None, session="", source="system", **fields):
        """Check an event and add it to the log. Returns the event as written.

        Raises InvalidEvent or secrets.SecretRefused; in both cases nothing is written.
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
        secrets.check("\n".join(_strings(event)), self._known)
        self._write(LOG, json.dumps(event, ensure_ascii=False, sort_keys=False) + "\n", append=True)
        if type.startswith("fact."):
            self.write_facts_md()
        return event

    def events(self):
        """Every event in the log. Lines that are not JSON objects are skipped."""
        result = []
        try:
            with open(os.path.join(self.root, LOG), encoding="utf-8") as handle:
                for line in handle:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(event, dict) and "type" in event:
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
        """Rebuild FACTS.md from the log. Writes only when the text changed."""
        if not os.path.exists(os.path.join(self.root, LOG)):
            return False
        text = render.facts_md(self.current())
        if self._read(FACTS_MD) == text:
            return False
        self._write(FACTS_MD, text)
        return True

    # ---- this checkout only: .facts/local/ ----------------------------------

    def write_local(self, name, text, append=False):
        return self._write(os.path.join("local", name), text, append)

    def read_local(self, name):
        return self._read(os.path.join("local", name))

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
            with open(os.path.join(self.root, name), encoding="utf-8") as handle:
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
        for _, _, files in os.walk(os.path.join(self.root, "local")):
            if files:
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
