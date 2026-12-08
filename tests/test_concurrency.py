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

    def test_no_line_of_the_log_is_lost_or_mixed(self):
        before = len(self.log())
        self.batch({"command": "npm install left-pad"})
        # Every line parses (self.log() would raise) and each event is there once.
        ids = [event["id"] for event in self.log()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreater(len(ids), before)
        self.assertNotIn("\n\n", self.read(".facts", "events.jsonl"))   # and none is left empty

    def test_what_a_batch_of_commands_did_is_all_counted(self):
        self.batch({"command": "make build"}, event="PostToolUseFailure", error="exit 2")
        state = json.loads(self.read(".facts", "local", "session", "A", "checks.json"))
        self.assertEqual((state["n"], len(state["failed"])), (BATCH, BATCH))


class Lock(helper.ProjectCase):
    def test_a_lock_that_cannot_be_had_does_not_stop_the_step(self):
        store, done = self.store(), []
        with store.locked():
            with store.locked(wait=0.05):   # held above: this one gives up and goes on
                done.append(1)
        self.assertEqual(done, [1])
        self.assertTrue(store.remove_if_unused())   # the lock file alone does not make the folder used


if __name__ == "__main__":
    import unittest
    unittest.main()
