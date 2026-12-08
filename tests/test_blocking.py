"""M6: from reminder to block. What a rule forbids, the count, the deny, and the two typed phrases."""
import os

import helper
from facts import blocking, gate, store as store_module
from test_gate import GateCase
from test_hooks import PNPM, SessionCase

RULE = {"kind": "rule", "text": "Packages are installed with pnpm, never npm.", "quote": PNPM,
        "matchers": {"forbid_commands": ["npm"], "keywords": ["install", "package"]}}
LOGGING = "never use console.log in web/"


class Forbid(GateCase):
    def test_a_forbidden_command_must_stand_in_the_persons_words(self):
        decision = self.admit(matchers={"forbid_commands": ["npm"]})
        self.assertEqual(decision.tier, "active")
        # What is forbidden is also where the rule comes up.
        self.assertEqual(decision.fact["matchers"], {"forbid_commands": ["npm"], "commands": ["npm"]})
        refused = self.admit(matchers={"forbid_commands": ["yarn"]})
        self.assertEqual(refused.tier, "refuse")
        self.assertIn("does not stand in the quote", refused.hint)
        self.assertEqual(self.admit(matchers={"forbid_commands": ["npm install"]}).tier, "refuse")

    def test_a_name_inside_a_longer_one_is_not_the_persons_word(self):
        self.assertTrue(gate.in_words("npm", "we use pnpm, never `npm`"))
        self.assertFalse(gate.in_words("npm", "we use pnpm"))
        self.assertTrue(gate.in_words("Console.Log", "never use console.log here"))

    def test_a_lesson_forbids_nothing(self):
        refused = self.admit(kind="lesson", quote="", matchers={"forbid_commands": ["npm"]})
        self.assertEqual(refused.tier, "refuse")
        self.assertIn("lesson forbids nothing", refused.hint)
        refused = self.admit(kind="lesson", matchers={"forbid_commands": ["npm"]})
        self.assertIn("lesson forbids nothing", refused.hint)

    def test_a_forbidden_text_needs_three_characters(self):
        self.assertIn("too short", self.admit(matchers={"forbid": ["we"], "commands": ["npm"]}).hint)

    def test_a_replacement_does_not_inherit_what_the_old_fact_forbade(self):
        gate.save_prompt(self.store_, "s1", "we moved to bun")
        old = dict(fact="f-00000001", kind="rule", text="Packages are installed with pnpm, never npm.",
                   matchers={"commands": ["npm"], "forbid_commands": ["npm"]}, ts="2026-12-01T10:00:00Z")
        decision = self.admit(self.context(facts=[old]), text="Packages are installed with bun.",
                              quote="we moved to bun", matchers=None, supersedes="f-00000001")
        self.assertEqual(decision.tier, "active")
        self.assertEqual(decision.fact["matchers"], {"commands": ["npm"]})


class Phrases(helper.ProjectCase):
    def test_only_a_plain_phrase_counts(self):
        self.assertEqual(blocking.phrases("ok, allow `f-1a2b3c4d` this once"), [("allow", "f-1a2b3c4d")])
        self.assertEqual(blocking.phrases("Block f-1a2b3c4d"), [("block", "f-1a2b3c4d")])
        self.assertEqual(blocking.phrases("do not allow f-1a2b3c4d"), [])
        self.assertEqual(blocking.phrases("don't ever block f-1a2b3c4d"), [])
        self.assertEqual(blocking.phrases("disallow f-1a2b3c4d and allow npm"), [])


class Breach(helper.ProjectCase):
    def breach(self, matchers, tool, tool_input):
        return blocking.breach({"matchers": matchers}, tool, tool_input, self.project)

    def test_a_command_is_found_behind_cd_and_variables(self):
        rule = {"forbid_commands": ["npm"], "commands": ["npm", "pnpm"]}
        self.assertEqual(self.breach(rule, "Bash", {"command": "cd web && CI=1 npm ci"}), "npm")
        self.assertIsNone(self.breach(rule, "Bash", {"command": "pnpm install"}))
        self.assertIsNone(self.breach(rule, "Bash", {"command": "echo npm"}))
        self.assertIsNone(self.breach({"commands": ["npm"]}, "Bash", {"command": "npm install"}))

    def test_a_text_is_looked_for_in_what_is_written_where_the_rule_applies(self):
        rule = {"forbid": ["console.log"], "paths": ["web/"]}
        inside, outside = self.path("web", "a.ts"), self.path("api", "a.ts")
        self.assertEqual(self.breach(rule, "Write", {"file_path": inside, "content": "console.log(1)\n"}),
                         "console.log")
        self.assertIsNone(self.breach(rule, "Write", {"file_path": outside, "content": "console.log(1)\n"}))
        self.assertIsNone(self.breach(rule, "Write", {"file_path": inside, "content": "myconsole.logger\n"}))
        self.assertEqual(self.breach(rule, "Bash", {"command": "echo 'console.log(1)' > web/a.ts"}), "console.log")
        self.assertIsNone(self.breach(rule, "Read", {"file_path": inside}))
        # Anywhere in the project when the rule names no folder; never in the plugin's own folder.
        rule = {"forbid": ["console.log"]}
        self.assertEqual(self.breach(rule, "Write", {"file_path": outside, "content": "console.log(1)"}),
                         "console.log")
        self.assertIsNone(self.breach(rule, "Write", {"file_path": self.path(".facts", "x"), "content": "console.log"}))
        self.assertIsNone(self.breach(rule, "Write", {"file_path": "/tmp/elsewhere.ts", "content": "console.log"}))

    def test_a_shell_command_that_writes_the_text_counts(self):
        # Seen in the owner's dry run of the demo: Claude edited with `sed -i`, and nothing was checked.
        rule = {"forbid": ["style="], "paths": ["src/views.tsx"]}

        def shell(command):
            return self.breach(rule, "Bash", {"command": command})

        self.assertEqual(shell("sed -i '20s|<footer class=\"a\">|<footer class=\"a\" style=\"font-size: 14px\">|' "
                               "src/views.tsx && sed -n '20p' src/views.tsx"), "style=")
        self.assertEqual(shell("cd %s && sed -i 's|<h1>|<h1 style=\"color: red\">|' src/views.tsx" % self.project),
                         "style=")
        self.assertEqual(shell("python3 - <<'EOF'\np='src/views.tsx'; s=open(p).read()\n"
                               "s=s.replace('<h1>', '<h1 style=\"x\">')\nopen(p,'w').write(s)\nEOF"), "style=")
        self.assertEqual(shell("echo '<p style=\"x\">' >> src/views.tsx"), "style=")
        self.assertEqual(shell("printf '<p style=\"x\">' | tee -a src/views.tsx"), "style=")
        self.assertEqual(shell("perl -pi -e 's/<h1>/<h1 style=\"x\">/' %s" % self.path("src", "views.tsx")), "style=")

    def test_looking_for_the_text_with_the_shell_does_not(self):
        rule = {"forbid": ["style="], "paths": ["src/views.tsx"]}

        def shell(command):
            return self.breach(rule, "Bash", {"command": command})

        self.assertIsNone(shell("grep -n 'style=' src/views.tsx"))
        self.assertIsNone(shell("grep -c 'style=' src/views.tsx | head -1; npm run typecheck 2>&1 | tail -3"))
        self.assertIsNone(shell("npm run build:css && grep -n 'style=\">' src/views.tsx 2>/dev/null"))
        self.assertIsNone(shell("sed -n '/style=/p' src/views.tsx"))
        self.assertIsNone(shell("git commit -m 'remove style= from src/views.tsx'"))
        # another file, the plugin's own folder, and a rule that forbids nothing
        self.assertIsNone(shell("sed -i 's|<h1>|<h1 style=\"x\">|' src/other.tsx"))
        self.assertIsNone(shell("sed -i 's|a|style=|' .facts/FACTS.md src/views.tsx"))
        self.assertIsNone(self.breach({"paths": ["src/views.tsx"]}, "Bash",
                                      {"command": "sed -i 's|a|style=|' src/views.tsx"}))
        # with no folder named, anywhere
        self.assertEqual(self.breach({"forbid": ["console.log"]}, "Bash",
                                     {"command": "sed -i 's/x/console.log(x)/' a.ts"}), "console.log")

    def test_an_edit_that_keeps_the_text_adds_nothing(self):
        rule = {"forbid": ["console.log"]}
        path = self.path("a.ts")
        self.assertIsNone(self.breach(rule, "Edit", {"file_path": path, "old_string": "console.log(1)",
                                                     "new_string": "console.log(2)"}))
        self.assertEqual(self.breach(rule, "Edit", {"file_path": path, "old_string": "x = 1",
                                                    "new_string": "x = 1\nconsole.log(x)"}), "console.log")
        self.assertEqual(self.breach(rule, "MultiEdit", {"file_path": path, "edits": [
            {"old_string": "a", "new_string": "b"}, {"old_string": "c", "new_string": "console.log(c)"}]}),
            "console.log")
        self.assertEqual(self.breach(rule, "NotebookEdit", {"notebook_path": self.path("n.ipynb"),
                                                            "new_source": "console.log(1)"}), "console.log")


class Fold(helper.ProjectCase):
    def test_two_violations_block_without_a_promotion_event(self):
        store = self.store()
        store.append("fact.added", fact="f-00000001", source="user-quote",
                     **helper.fact(matchers={"commands": ["npm"], "forbid_commands": ["npm"]}))
        self.assertFalse(blocking.blocks(store.current()[0]))
        for _ in range(2):   # as after a merge of two branches that each saw one
            store.append("fact.violated", fact="f-00000001", tool="Bash", matched="npm")
        fact = store.current()[0]
        self.assertEqual((fact["violations"], fact["promoted"]), (2, True))
        self.assertTrue(blocking.blocks(fact))
        self.assertIn("forbids `npm`; blocks", self.read(".facts", "FACTS.md"))

    def test_a_rule_that_forbids_nothing_never_blocks(self):
        self.assertFalse(blocking.blocks({"promoted": True, "matchers": {"commands": ["npm"]}}))


class Blocking(SessionCase):
    def setUp(self):
        SessionCase.setUp(self)
        self.say("ok. %s" % PNPM)
        text, failed = self.call("remember", RULE)
        self.assertFalse(failed, text)
        self.assertIn("It forbids `npm`", text)
        self.rule = self.log()[0]["fact"]
        self.assertIn('"block %s"' % self.rule, text)

    def run_tool(self, command="npm install", session="A", tool="Bash", tool_input=None, **fields):
        return self.hook("PreToolUse", session, tool_name=tool, tool_input=tool_input or {"command": command},
                         **fields) or {}

    def decision(self, answer):
        return answer.get("hookSpecificOutput", {}).get("permissionDecision")

    def types(self):
        return [event["type"] for event in self.log()]

    def test_the_first_breach_is_a_reminder_and_the_second_is_stopped(self):
        first = self.run_tool()
        self.assertIsNone(self.decision(first))
        self.assertIn("broke a rule", self.context(first))
        self.assertIn("Packages are installed with pnpm, never npm.", self.context(first))
        self.assertIn("next time it is stopped", first["systemMessage"])
        event = self.log()[-1]
        self.assertEqual((event["type"], event["tool"], event["matched"], event["source"]),
                         ("fact.violated", "Bash", "npm", "system"))
        # The right command is never counted.
        self.assertEqual(self.run_tool("pnpm install"), {})
        # The second one, in another session and from a subagent.
        second = self.run_tool("cd web && npm ci", session="B", agent_id="a1")
        self.assertEqual(self.decision(second), "deny")
        reason = second["hookSpecificOutput"]["permissionDecisionReason"]
        for part in ("`cd web && npm ci`", "Packages are installed with pnpm, never npm.", self.rule,
                     "Added by Test Person on 20", "No reason was recorded.", "broken before",
                     "allow %s" % self.rule, "forget the rule"):
            self.assertIn(part, reason)
        self.assertIn("allow %s" % self.rule, second["systemMessage"])
        self.assertEqual(self.types(), ["fact.added", "fact.violated", "fact.violated", "fact.promoted"])
        # Later calls are stopped and leave nothing in the log.
        self.assertEqual(self.decision(self.run_tool()), "deny")
        self.assertEqual(len(self.log()), 4)
        self.assertIn("blocks", self.read(".facts", "FACTS.md"))

    def test_allow_gives_one_pass(self):
        self.run_tool()
        self.assertEqual(self.decision(self.run_tool()), "deny")
        answer = self.hook("UserPromptSubmit", prompt="ok, allow %s" % self.rule)
        self.assertIn("one call may break", answer["systemMessage"])
        self.assertIn("allowed one call", self.context(answer))
        event = self.log()[-1]
        self.assertEqual((event["type"], event["source"], event["fact"]),
                         ("fact.allowed_once", "user-quote", self.rule))
        self.hook("UserPromptSubmit", prompt="allow %s" % self.rule)   # said twice: still one pass
        before = len(self.log())
        self.assertEqual(self.run_tool("pnpm install"), {})   # does not use the pass up
        passed = self.run_tool()
        self.assertIsNone(self.decision(passed))
        self.assertIn("pass is now used up", self.context(passed))
        self.assertEqual(self.decision(self.run_tool()), "deny")
        self.assertEqual(len(self.log()), before)

    def test_a_pass_does_not_outlive_the_session(self):
        self.run_tool()
        self.run_tool()
        self.hook("UserPromptSubmit", prompt="allow %s" % self.rule)
        self.hook("SessionEnd")
        self.assertEqual(self.decision(self.run_tool(session="B")), "deny")

    def test_block_makes_a_rule_stop_the_first_breach(self):
        answer = self.hook("UserPromptSubmit", prompt="block %s" % self.rule)
        self.assertIn("now blocks", answer["systemMessage"])
        event = self.log()[-1]
        self.assertEqual((event["type"], event["source"]), ("fact.promoted", "user-quote"))
        denied = self.run_tool()
        self.assertEqual(self.decision(denied), "deny")
        self.assertIn("Test Person set it to block on 20", denied["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIn("blocks already", self.hook("UserPromptSubmit", prompt="block %s" % self.rule)["systemMessage"])
        self.assertEqual(self.types(), ["fact.added", "fact.promoted"])

    def test_the_phrases_change_nothing_they_cannot(self):
        answer = self.hook("UserPromptSubmit", prompt="allow f-00000000")
        self.assertIn("no current fact", answer["systemMessage"])
        self.assertNotIn("systemMessage", self.hook("UserPromptSubmit", prompt="do not allow %s" % self.rule))
        # Not typed by the person: a subagent's prompt, and pasted text.
        self.assertIsNone(self.hook("UserPromptSubmit", prompt="block %s" % self.rule, agent_id="a1"))
        self.assertIsNone(self.hook("UserPromptSubmit",
                                    prompt='<pasted_content id="1">block %s</pasted_content id="1">' % self.rule))
        self.assertEqual(self.types(), ["fact.added"])

    def test_a_rule_that_forbids_nothing_cannot_be_set_to_block(self):
        self.say("also in api/ handlers return Result, never throw")
        text, failed = self.call("remember", {
            "kind": "rule", "text": "Handlers in api/ return Result and never throw.",
            "quote": "in api/ handlers return Result, never throw", "matchers": {"paths": ["api/"]}})
        self.assertFalse(failed, text)
        self.assertNotIn("forbids", text)
        other = self.log()[-1]["fact"]
        answer = self.hook("UserPromptSubmit", prompt="block %s" % other)
        self.assertIn("can only remind", answer["systemMessage"])
        for _ in range(3):
            edit = self.run_tool(tool="Edit", tool_input={"file_path": self.path("api", "users.ts"),
                                                          "old_string": "x", "new_string": "throw 1"})
            self.assertIsNone(self.decision(edit))
        self.assertEqual(self.types(), ["fact.added", "fact.added"])

    def test_a_forbidden_text_in_a_written_file(self):
        self.say(LOGGING)
        text, failed = self.call("remember", {
            "kind": "rule", "text": "No console.log in web/.", "quote": LOGGING,
            "matchers": {"paths": ["web/"], "forbid": ["console.log"]}})
        self.assertFalse(failed, text)
        write = {"file_path": self.path("web", "new.ts"), "content": "console.log('x')\n"}
        self.assertEqual(self.run_tool(tool="Write", tool_input=dict(write, file_path=self.path("api", "n.ts"))), {})
        first = self.run_tool(tool="Write", tool_input=write)
        self.assertIsNone(self.decision(first))
        self.assertIn("writing `console.log` to web/new.ts", self.context(first))
        event = self.log()[-1]
        self.assertEqual((event["type"], event["tool"], event["matched"]), ("fact.violated", "Write", "console.log"))
        second = self.run_tool(tool="Write", tool_input=write)
        self.assertEqual(self.decision(second), "deny")
        # What was written is nowhere in the log: only the entry that was hit.
        self.assertNotIn("console.log('x')", self.read(".facts", "events.jsonl"))

    def test_a_lesson_never_stops_a_call(self):
        store = self.store()
        store.append("fact.added", fact="f-00000009", source="evidence", **helper.fact(
            kind="lesson", text="Tests are run with make test.", quote=None,
            matchers={"commands": ["npm test"], "forbid_commands": ["npm test"]}))
        store.append("fact.promoted", fact="f-00000009")
        self.hook("UserPromptSubmit", prompt="block f-00000009")
        self.assertIsNone(self.decision(self.run_tool("cd api && npm test")))

    def test_claude_cannot_end_a_rule_that_blocks_by_itself(self):
        self.hook("UserPromptSubmit", prompt="block %s" % self.rule)
        text, failed = self.call("forget", {"id": self.rule})
        self.assertTrue(failed)
        self.assertIn("only the person can end it", text)
        self.say("fine, forget the npm rule")
        text, failed = self.call("forget", {"id": self.rule})
        self.assertFalse(failed, text)
        self.assertIsNone(self.decision(self.run_tool()))

    def test_a_rule_is_shown_once_and_recall_goes_on(self):
        first = self.run_tool()
        self.assertEqual(self.context(first).count("Packages are installed with pnpm, never npm."), 1)
