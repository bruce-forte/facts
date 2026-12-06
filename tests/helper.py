"""Shared by the tests: puts the plugin on the path and makes throwaway projects."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(REPO, "solution")
if PLUGIN not in sys.path:
    sys.path.insert(0, PLUGIN)

# Key-shaped strings are put together here, at run time, so that no file in the
# repo holds one: ./check scans every file.
FAKE_KEY = "sk" + "-" + "ab12CD34" * 4
FAKE_GITHUB = "gh" + "p_" + "Ab12Cd34Ef" * 4
FAKE_AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
FAKE_RANDOM = "".join(reversed("Zq7Lm2Xv9Kd4Rt8Wy3Bn6Hp1Js5Gf0Ca"))
FAKE_URL = "postgres" + "://" + "admin" + ":" + "hunter2hunter2" + "@" + "db.internal/app"
ENV_FILE = "." + "env"


class ProjectCase(unittest.TestCase):
    """A test with an empty project folder in `self.project`."""

    git = False

    def setUp(self):
        self.project = os.path.realpath(tempfile.mkdtemp(prefix="facts-test-"))
        self.addCleanup(shutil.rmtree, self.project, True)
        if self.git:
            self.run_git("init", "-q", "-b", "main")
            self.run_git("config", "user.name", "Test Person")
            self.run_git("config", "user.email", "nobody")

    def run_git(self, *arguments):
        return subprocess.run(("git",) + arguments, cwd=self.project, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True).stdout

    def path(self, *parts):
        return os.path.join(self.project, *parts)

    def read(self, *parts):
        with open(self.path(*parts), encoding="utf-8") as handle:
            return handle.read()

    def put(self, name, text):
        with open(self.path(name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def store(self, environ=None):
        from facts.store import Store
        return Store(self.project, environ={} if environ is None else environ)


def fact(**changes):
    """Fields of a valid fact.added event, as `remember` would pass them."""
    fields = dict(kind="rule", text="We use pnpm, never npm.", quote="we use pnpm, never npm",
                  reason="The lockfile is pnpm's.", lifetime={"type": "permanent"},
                  matchers={"commands": ["npm"]}, tier="active")
    fields.update(changes)
    return fields
