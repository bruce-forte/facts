"""The launcher and the dispatcher, run the way Claude Code runs them: sh run.sh <event>."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import helper

RUN = os.path.join(helper.PLUGIN, "run.sh")
EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop",
          "SessionEnd"]
TOOLS = ["sh", "dirname", "uname", "git"]


class LauncherCase(helper.ProjectCase):
    def setUp(self):
        helper.ProjectCase.setUp(self)
        # A PATH with the few tools the launcher needs and the Python under test.
        self.bin = tempfile.mkdtemp(prefix="facts-bin-")
        self.addCleanup(shutil.rmtree, self.bin, True)
        for tool in TOOLS:
            found = shutil.which(tool)
            if found:
                os.symlink(found, os.path.join(self.bin, tool))
        self.python = os.path.join(self.bin, "python3")
        os.symlink(sys.executable, self.python)

    def fake_python(self, script):
        os.remove(self.python)
        with open(self.python, "w") as handle:
            handle.write("#!/bin/sh\n" + script + "\n")
        os.chmod(self.python, 0o755)

    def run_hook(self, event, payload=None, plugin=helper.PLUGIN, stdin=None):
        if payload is None:
            payload = {"hook_event_name": event, "session_id": "s1", "cwd": self.project}
        done = subprocess.run(
            [os.path.join(self.bin, "sh"), os.path.join(plugin, "run.sh"), event],
            input=json.dumps(payload) if stdin is None else stdin, cwd=self.project,
            env=dict({"PATH": self.bin, "CLAUDE_PROJECT_DIR": self.project, "HOME": self.project},
                     **getattr(self, "environ", {})),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=30)
        return done

    def broken_plugin(self):
        """A copy of the plugin whose event handling always fails."""
        copy = os.path.join(tempfile.mkdtemp(prefix="facts-plugin-"), "solution")
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), True)
        shutil.copytree(helper.PLUGIN, copy, ignore=shutil.ignore_patterns("__pycache__"))
        path = os.path.join(copy, "facts", "dispatcher.py")
        with open(path) as handle:
            text = handle.read()
        marker = '    session = payload.get("session_id") or ""\n'
        assert marker in text
        with open(path, "w") as handle:
            handle.write(text.replace(marker, "    raise RuntimeError('boom')\n"))
        return copy


class Quiet(LauncherCase):
    def test_every_event_does_nothing_and_exits_0(self):
        for event in EVENTS:
            done = self.run_hook(event)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""), event)
        self.assertEqual(os.listdir(self.project), [])

    def test_hooks_file_sends_every_event_to_the_launcher(self):
        with open(os.path.join(helper.PLUGIN, "hooks", "hooks.json")) as handle:
            hooks = json.load(handle)["hooks"]
        self.assertEqual(sorted(hooks), sorted(EVENTS))
        for event, entries in hooks.items():
            hook = entries[0]["hooks"][0]
            self.assertEqual((hook["command"], hook["args"]), ("sh", ["${CLAUDE_PLUGIN_ROOT}/run.sh", event]))

    def test_nothing_is_written_into_the_plugin_folder(self):
        before = sorted(os.listdir(os.path.join(helper.PLUGIN, "facts")))
        self.run_hook("SessionStart")
        self.assertEqual(sorted(os.listdir(os.path.join(helper.PLUGIN, "facts"))), before)

    def test_code_in_the_project_folder_is_not_imported(self):
        os.mkdir(self.path("facts"))
        self.put(os.path.join("facts", "__init__.py"), "raise SystemExit(7)\n")
        self.put("json.py", "raise SystemExit(7)\n")
        done = self.run_hook("SessionStart")
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_empty_or_broken_input_is_survived(self):
        for text in ("", "not json", "[1]"):
            done = self.run_hook("PreToolUse", stdin=text)
            self.assertEqual(done.returncode, 0, text)


class SessionStart(LauncherCase):
    def test_session_start_clears_old_session_data_and_rebuilds_facts_md(self):
        store = self.store()
        store.append("fact.added", fact="f-00000001", source="user-quote", **helper.fact())
        store.write_local(store.session_file("old", "x"), "1\n")
        self.put(os.path.join(".facts", "FACTS.md"), "stale\n")
        self.assertEqual(self.run_hook("SessionStart").stdout, "")
        self.assertIn("We use pnpm", self.read(".facts", "FACTS.md"))
        self.assertEqual(os.listdir(self.path(".facts", "local", "session")), [])


class FailOpen(LauncherCase):
    def warning(self, done):
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)["systemMessage"]

    def test_without_python_one_warning_at_session_start_and_work_continues(self):
        os.remove(self.python)
        self.assertIn("python3 was not found", self.warning(self.run_hook("SessionStart")))
        for event in EVENTS[1:]:
            done = self.run_hook(event)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""), event)

    def test_python_that_cannot_start_the_program(self):
        self.fake_python("exit 1")
        self.assertIn("could not run", self.warning(self.run_hook("SessionStart")))
        self.assertEqual(self.run_hook("PreToolUse").stdout, "")

    def test_crash_is_logged_and_warned_once_per_session(self):
        plugin = self.broken_plugin()
        first = self.run_hook("UserPromptSubmit", plugin=plugin)
        self.assertIn("internal error (RuntimeError)", self.warning(first))
        for event in ("PreToolUse", "Stop"):
            done = self.run_hook(event, plugin=plugin)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))
        log = self.read(".facts", "local", "errors.log").splitlines()
        self.assertEqual(len(log), 3)
        self.assertIn("UserPromptSubmit RuntimeError: boom", log[0])
        other = self.run_hook("Stop", {"hook_event_name": "Stop", "session_id": "s2"}, plugin=plugin)
        self.assertIn("internal error", self.warning(other))

    def test_crash_when_the_store_cannot_write(self):
        plugin = self.broken_plugin()
        self.put(".facts", "a file where the folder should be\n")
        self.assertIn("internal error", self.warning(self.run_hook("SessionStart", plugin=plugin)))
        done = self.run_hook("PreToolUse", plugin=plugin)
        self.assertEqual((done.returncode, done.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
