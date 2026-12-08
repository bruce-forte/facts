"""Secret check, run by the store before anything is written.

`scan(text, known)` returns the reasons a text must not be stored, or an empty
list. A reason names the kind of secret, never the value. `known_values(...)`
collects the values this project treats as secret: from its `.env*` files and
from the environment.

Hashes, ids and paths are not secrets: a string of hex digits, a UUID and
anything split by `/` or `.` pass the "long random string" test.
"""
import math
import os
import re

# Known key shapes. Our own list.
_SHAPES = [
    ("an API key", r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}"),
    ("an API key", r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}"),
    ("a GitHub token", r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    ("a GitHub token", r"\bgithub_pat_[A-Za-z0-9_]{30,}"),
    ("an npm token", r"\bnpm_[A-Za-z0-9]{30,}"),
    ("an AWS key id", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("a Slack token", r"\bxox[abeprs]-[A-Za-z0-9-]{10,}"),
    ("a Google API key", r"\bAIza[0-9A-Za-z_-]{30,}"),
    ("a private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("a web token", r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    ("a bearer token", r"\b[Bb]earer\s+[A-Za-z0-9._~+/-]{20,}"),
    ("a URL with a password", r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@"),
    ("a password assignment",
     r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key)\b\s*[=:]\s*[\"']?[^\s\"']{8,}"),
]
_SHAPES = [(name, re.compile(pattern)) for name, pattern in _SHAPES]

# `auth`, but not `author`: GIT_AUTHOR_NAME holds the name every event is signed with.
_SECRET_NAME = re.compile(
    r"(?i)(key|token|secret|passw|pwd|credential|auth(?!or(?!i))|private|signature|cookie|session|dsn|salt)")
_ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*?)\s*$")
_CANDIDATE = re.compile(r"[A-Za-z0-9_+=-]{24,}")
_HEX = re.compile(r"(?i)^(?:0x)?[0-9a-f]+$")
_UUID = re.compile(r"(?i)^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_PLAIN_WORDS = re.compile(r"^[A-Za-z]+(?:[ _.,-]+[A-Za-z]+)*$")
_NUMBER = re.compile(r"^[0-9.,:_-]+$")
_URL_NO_PASSWORD = re.compile(r"^[a-z][a-z0-9+.-]*://[^\s:@]+(?::[0-9]+)?(?:[/?#]\S*)?$")

# Environment variables that are never secrets, whatever their name says.
_ENV_SKIP = {"CLAUDE_CODE_SESSION_ID", "SSH_AUTH_SOCK", "XAUTHORITY", "GPG_TTY", "XDG_SESSION_ID",
             "XDG_SESSION_TYPE", "XDG_SESSION_CLASS", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION"}
# A session id is an id. Claude Code started from inside another session carries
# the ids of both (CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS), and every event names its session.
_ENV_SKIP_NAME = re.compile(r"SESSION_IDS?$")


class SecretRefused(Exception):
    """A write was refused because the text holds a secret. Carries reasons, never values."""

    def __init__(self, reasons):
        self.reasons = list(reasons)
        Exception.__init__(
            self, "not stored: the text holds %s. Say it again without the value." % ", ".join(self.reasons))


def _entropy(text):
    counts = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    size = float(len(text))
    return -sum(n / size * math.log(n / size, 2) for n in counts.values())


def _is_path(value):
    return value.startswith(("/", "./", "../", "~/")) and " " not in value


def _looks_random(token):
    """A long string with no meaning: mixed letters and digits, high entropy."""
    if _HEX.match(token) or _UUID.match(token):
        return False
    digits = sum(ch.isdigit() for ch in token)
    lower = any(ch.islower() for ch in token)
    upper = any(ch.isupper() for ch in token)
    if digits < 3 or not (lower or upper):
        return False
    # In a key the digits are scattered; in a name they sit together (Helpers2024).
    switches = sum(1 for a, b in zip(token, token[1:]) if a.isdigit() != b.isdigit())
    if switches < 4:
        return False
    entropy = _entropy(token)
    if lower and upper:
        return entropy >= 3.7
    return len(token) >= 32 and entropy >= 4.0


def _secret_value(name, value):
    """Is this `name=value` from an env file or the environment worth guarding?"""
    named = bool(_SECRET_NAME.search(name))
    if len(value) < (6 if named else 8):
        return False
    if value.lower() in ("true", "false", "null", "none", "undefined", "changeme", "localhost"):
        return False
    if _NUMBER.match(value):
        return False
    if named:
        return not _is_path(value)
    if _is_path(value) or _URL_NO_PASSWORD.match(value) or _PLAIN_WORDS.match(value):
        return False
    return _looks_random(value) or any(shape.search(value) for _, shape in _SHAPES)


def _unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value.split(" #", 1)[0].strip()


def env_file_values(project_dir):
    """Values from the `.env*` files at the top of the project. Unreadable files are skipped."""
    values = set()
    try:
        names = sorted(os.listdir(project_dir))
    except OSError:
        return values
    for name in names:
        if not (name == ".env" or name.startswith(".env.") or name.endswith(".env")):
            continue
        path = os.path.join(project_dir, name)
        try:
            if not os.path.isfile(path) or os.path.getsize(path) > 1024 * 1024:
                continue
            with open(path, encoding="utf-8", errors="replace") as handle:
                lines = handle.read().splitlines()
        except OSError:
            continue
        for line in lines:
            found = _ENV_LINE.match(line)
            if not found or line.lstrip().startswith("#"):
                continue
            value = _unquote(found.group(2))
            if _secret_value(found.group(1), value):
                values.add(value)
    return values


def environ_values(environ):
    """Values of environment variables whose name says they are secret."""
    values = set()
    for name, value in environ.items():
        if name in _ENV_SKIP or _ENV_SKIP_NAME.search(name) or not _SECRET_NAME.search(name):
            continue
        if _secret_value(name, value):
            values.add(value)
    return values


def known_values(project_dir, environ=None):
    values = env_file_values(project_dir)
    values.update(environ_values(os.environ if environ is None else environ))
    return values


def scan(text, known=()):
    """Reasons why `text` must not be stored; empty when it is clean."""
    reasons = []
    if any(value and value in text for value in known):
        reasons.append("a value from this project's env files or environment")
    for name, shape in _SHAPES:
        if shape.search(text) and name not in reasons:
            reasons.append(name)
    if not reasons and any(_looks_random(token) for token in _CANDIDATE.findall(text)):
        reasons.append("a long random string that looks like a key")
    return reasons


def check(text, known=()):
    """Raise SecretRefused when `text` holds a secret."""
    reasons = scan(text, known)
    if reasons:
        raise SecretRefused(reasons)
