"""Hooks that run at the same time: Claude Code starts one process per tool call of a parallel batch."""
import json
import os
import subprocess

import helper
from test_blocking import RULE
from test_hooks import PNPM, SessionCase

BATCH = 6


class AtTheSameTime(SessionCase):
    def setUp(self):
        SessionCase.setUp(self)
        self.say(PNPM)
        text, failed = self.call("remember", RULE)
        self.assertFalse(failed, text)
        self.rule = self.log()[0]["fact"]

    def batch(self, tool_input, event="PreToolUse", tool="Bash", **fields):
        """One hook process per call, all started before any is waited for. Returns their answers."""
        payload = dict({"hook_event_name": event, "session_id": "A", "cwd": self.project, "tool_name": tool,
                        "tool_input": tool_input}, **fields)
        started = [subprocess.Popen(
            [os.path.join(self.bin, "sh"), os.path.join(helper.PLUGIN, "run.sh"), event], cwd=self.project,
            env={"PATH": self.bin, "CLAUDE_PROJECT_DIR": self.project, "HOME": self.project},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            for _ in range(BATCH)]
        for process in started:   # each reads its input to the end before it does anything
            process.stdin.write(json.dumps(payload))
            process.stdin.close()
        answers = []
        for process in started:
            out, err = process.stdout.read(), process.stderr.read()
            process.wait(timeout=60)
            process.stdout.close()
            process.stderr.close()
            self.assertEqual((process.returncode, err), (0, ""))
            answers.append(json.loads(out) if out.strip() else {})
        return answers

    def denied(self, answers):
        return len([answer for answer in answers
                    if answer.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"])

    def kinds(self):
        return [event["type"] for event in self.log()]

    def test_of_a_batch_that_breaks_a_rule_one_call_goes_through(self):
        answers = self.batch({"command": "npm install left-pad"})
        self.assertEqual(self.denied(answers), BATCH - 1)
        # One breach was let through and one more promoted the rule: the rest met a rule that blocks.
        self.assertEqual((self.kinds().count("fact.violated"), self.kinds().count("fact.promoted")), (2, 1))

    def test_one_pass_lets_one_call_of_a_batch_through(self):
        self.say("block %s" % self.rule)
        self.say("allow %s" % self.rule)
        self.assertEqual(self.denied(self.batch({"command": "npm install left-pad"})), BATCH - 1)
        self.assertEqual(self.denied(self.batch({"command": "npm install left-pad"})), BATCH)


    def test_what_a_batch_of_commands_did_is_all_counted(self):
        self.batch({"command": "make build"}, event="PostToolUseFailure", error="exit 2")
        state = json.loads(self.read(".facts", "local", "session", "A", "checks.json"))
        self.assertEqual((state["n"], len(state["failed"])), (BATCH, BATCH))


WRITER = """
import sys
sys.path.insert(0, sys.argv[1])
from facts.store import Store
store = Store(sys.argv[2], environ={})
for n in range(40):
    store.write_local("long.txt", "%s-%d-%s\\n" % (sys.argv[3], n, "x" * 80000), append=True)
"""


class Lock(helper.ProjectCase):
    def test_long_lines_of_writers_at_the_same_time_are_not_lost_mixed_or_left_empty(self):
        import sys
        started = [subprocess.Popen([sys.executable, "-B", "-c", WRITER, helper.PLUGIN, self.project, "w%d" % n])
                   for n in range(8)]
        self.assertEqual([process.wait(timeout=60) for process in started], [0] * 8)
        lines = self.read(".facts", "local", "long.txt").split("\n")
        self.assertEqual(lines.pop(), "")
        self.assertEqual(sorted(line[:line.index("-x")] for line in lines if line.endswith("x" * 80000)),
                         sorted("w%d-%d" % (w, n) for w in range(8) for n in range(40)))
        self.assertEqual(len(lines), 320)

    def test_a_stuck_holder_of_the_log_does_not_hold_an_append_up_for_long(self):
        import fcntl
        import time
        store = self.store()
        store.write_local("a.txt", "one\n", append=True)
        with open(self.path(".facts", "local", "a.txt")) as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            started = time.time()
            store.write_local("a.txt", "two\n", append=True)
        self.assertLess(time.time() - started, 3)
        self.assertEqual(store.read_local("a.txt"), "one\ntwo\n")

    def test_a_step_that_ran_without_the_lock_is_noted(self):
        store = self.store()
        with store.locked():
            with store.locked(wait=0.05):
                pass
        self.assertIn("lock OSError: not had in 0.05 seconds", store.read_local("errors.log"))

    def test_a_lock_that_cannot_be_had_does_not_stop_the_step(self):
        store, done = self.store(), []
        with store.locked():
            with store.locked(wait=0.05):   # held above: this one gives up and goes on
                done.append(1)
        self.assertEqual(done, [1])

    def test_the_lock_file_alone_does_not_make_the_folder_used(self):
        store = self.store()
        with store.locked():
            pass
        self.assertTrue(store.remove_if_unused())


if __name__ == "__main__":
    import unittest
    unittest.main()
