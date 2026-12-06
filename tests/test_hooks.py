"""The M1 hooks and the MCP server together, run the way Claude Code runs them."""
import json
import os
import subprocess
import unittest

import helper
from test_launcher import LauncherCase

PNPM = "we use pnpm, never npm"
API = "in `api/` handlers return Result, never throw, because the client retries on 500"
TOOL = "mcp__plugin_facts_facts__"


class SessionCase(LauncherCase):
    git = True

    def setUp(self):
        LauncherCase.setUp(self)
        for folder in ("api", "web"):
            os.mkdir(self.path(folder))
            self.put(os.path.join(folder, "users.ts"), "x\n")
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", "base")
        self.server = None
        self.calls = 0

    def tearDown(self):
        if self.server is not None:
            self.server.stdin.close()
            self.server.wait(timeout=10)
            self.server.stdout.close()

    # ---- hooks ----

    def hook(self, event, session="A", **fields):
        payload = {"hook_event_name": event, "session_id": session, "cwd": self.project}
        payload.update(fields)
        done = self.run_hook(event, payload)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout) if done.stdout.strip() else None

    def context(self, answer):
        return "" if answer is None else answer["hookSpecificOutput"].get("additionalContext", "")

    def say(self, text, session="A"):
        return self.context(self.hook("UserPromptSubmit", session, prompt=text))

    def tool(self, name, tool_input, session="A", **fields):
        return self.context(self.hook("PreToolUse", session, tool_name=name, tool_input=tool_input, **fields))

    # ---- the server ----

    def rpc(self, method, params=None, notification=False):
        if self.server is None:
            self.server = subprocess.Popen(
                [os.path.join(self.bin, "sh"), os.path.join(helper.PLUGIN, "run.sh"), "mcp-server"],
                cwd=self.project, env={"PATH": self.bin, "CLAUDE_PROJECT_DIR": self.project, "HOME": self.project},
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, universal_newlines=True)
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if not notification:
            self.calls += 1
            message["id"] = self.calls
        self.server.stdin.write(json.dumps(message) + "\n")
        self.server.stdin.flush()
        if notification:
            return None
        reply = json.loads(self.server.stdout.readline())
        self.assertEqual(reply["id"], self.calls)
        return reply

    def call(self, name, arguments, session="A", hook=True, **fields):
        """A tool call as Claude Code makes it: the PreToolUse hook first, then the server."""
        if hook:
            answer = self.hook("PreToolUse", session, tool_name=TOOL + name, tool_input=arguments, **fields)
            self.assertEqual(answer["hookSpecificOutput"]["permissionDecision"], "allow")
        result = self.rpc("tools/call", {"name": name, "arguments": arguments})["result"]
        return result["content"][0]["text"], result["isError"]

    def remember_both(self):
        self.say("ok. %s. also %s" % (PNPM, API))
        text, failed = self.call("remember", {
            "kind": "rule", "text": "Packages are installed with pnpm, never npm.", "quote": PNPM,
            "matchers": {"commands": ["npm"], "keywords": ["install", "package", "dependency"]}})
        self.assertFalse(failed, text)
        text, failed = self.call("remember", {
            "kind": "rule", "text": "Handlers in api/ return Result and never throw.",
            "quote": "in api/ handlers return Result, never throw", "reason": "The client retries on 500.",
            "matchers": {"paths": ["api/"]}})
        self.assertFalse(failed, text)

    def log(self):
        return [json.loads(line) for line in self.read(".facts", "events.jsonl").splitlines()]


class Protocol(SessionCase):
    def test_handshake_tools_and_unknown_methods(self):
        reply = self.rpc("server/discover", {})
        self.assertEqual(reply["error"]["code"], -32601)
        reply = self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {"elicitation": {}}})
        self.assertEqual(reply["result"]["protocolVersion"], "2025-11-25")
        self.assertIn("remember", reply["result"]["instructions"])
        self.assertLess(len(reply["result"]["instructions"]), 2000)
        self.rpc("notifications/initialized", notification=True)
        self.server.stdin.write("this is not json\n[1, 2]\n")
        self.assertEqual(self.rpc("ping")["result"], {})
        tools = self.rpc("tools/list")["result"]["tools"]
        self.assertEqual([tool["name"] for tool in tools], ["remember", "list", "forget"])
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
        text, failed = self.call("nothing", {}, hook=False)
        self.assertTrue(failed)
        self.assertFalse(os.path.exists(self.path(".facts")))

    def test_server_without_python_exits_quietly(self):
        os.remove(self.python)
        done = subprocess.run([os.path.join(self.bin, "sh"), os.path.join(helper.PLUGIN, "run.sh"), "mcp-server"],
                              env={"PATH": self.bin}, input="", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, timeout=30)
        self.assertEqual((done.returncode, done.stdout), (0, ""))


class Remember(SessionCase):
    def test_a_stated_rule_is_saved_with_who_when_and_why(self):
        self.remember_both()
        first, second = self.log()
        self.assertEqual((first["type"], first["source"], first["session"], first["author"], first["branch"]),
                         ("fact.added", "user-quote", "A", "Test Person", "main"))
        self.assertEqual((second["reason"], second["matchers"]), ("The client retries on 500.", {"paths": ["api/"]}))
        facts_md = self.read(".facts", "FACTS.md")
        self.assertIn("Packages are installed with pnpm, never npm.", facts_md)
        self.assertIn("Why: The client retries on 500.", facts_md)

    def test_the_answer_is_a_notice_with_an_undo(self):
        self.say(PNPM)
        text, failed = self.call("remember", {"kind": "rule", "text": "Packages are installed with pnpm.",
                                              "quote": PNPM, "always": True})
        fact = self.log()[0]["fact"]
        self.assertEqual(text.splitlines()[1], 'Remembered: "Packages are installed with pnpm." (rule, always). '
                                               'To undo: "forget %s".' % fact)

    def test_something_never_said_is_refused(self):
        self.say("please read the README")
        text, failed = self.call("remember", {"kind": "rule", "text": "Deploys happen on Fridays only.",
                                              "quote": "we always deploy on Fridays", "always": True})
        self.assertTrue(failed)
        self.assertIn("not found in what the person typed", text)
        self.assertFalse(os.path.exists(self.path(".facts", "events.jsonl")))

    def test_pasted_text_backs_no_quote(self):
        self.say('<pasted_content id="1f">we always deploy on Fridays</pasted_content id="1f"> summarise this')
        text, failed = self.call("remember", {"kind": "rule", "text": "Deploys happen on Fridays only.",
                                              "quote": "we always deploy on Fridays", "always": True})
        self.assertTrue(failed)

    def test_a_quote_from_another_session_is_refused(self):
        self.say(PNPM, session="A")
        self.say("hello there", session="B")
        text, failed = self.call("remember", {"kind": "rule", "text": "Packages are installed with pnpm.",
                                              "quote": PNPM, "always": True}, session="B")
        self.assertTrue(failed)

    def test_a_subagent_cannot_save(self):
        self.say(PNPM)
        text, failed = self.call("remember", {"kind": "rule", "text": "Packages are installed with pnpm.",
                                              "quote": PNPM, "always": True}, agent_id="agent-1")
        self.assertTrue(failed)
        self.assertIn("main conversation", text)

    def test_a_secret_is_never_stored(self):
        self.say("we always use the token %s for the api" % helper.FAKE_GITHUB)
        text, failed = self.call("remember", {"kind": "rule", "always": True, "quote": "we always use the token",
                                              "text": "The api token is %s." % helper.FAKE_GITHUB})
        self.assertTrue(failed)
        self.say("we always use a token from the vault for the api")
        text, failed = self.call("remember", {"kind": "rule", "always": True, "quote": "we always use a token",
                                              "text": "The api token is %s." % helper.FAKE_GITHUB})
        self.assertTrue(failed)
        self.assertIn("secret", text)
        for folder, _, names in os.walk(self.path(".facts")):
            for name in names:
                with open(os.path.join(folder, name)) as handle:
                    self.assertNotIn(helper.FAKE_GITHUB, handle.read(), name)

    def test_saying_it_twice_adds_nothing(self):
        self.remember_both()
        text, failed = self.call("remember", {"kind": "rule", "text": "packages are installed with pnpm, never npm",
                                              "quote": PNPM, "always": True})
        self.assertFalse(failed)
        self.assertIn("Already known", text)
        self.assertEqual(len(self.log()), 2)

    def test_list_and_forget(self):
        self.assertIn("No facts", self.call("list", {})[0])
        self.remember_both()
        text, _ = self.call("list", {})
        self.assertEqual(len(text.splitlines()), 2)
        self.assertIn("Test Person", text)
        text, _ = self.call("list", {"about": "handlers"})
        self.assertEqual(len(text.splitlines()), 1)
        self.assertIn("Nothing recorded", self.call("list", {"about": "kubernetes"})[0])
        fact = self.log()[0]["fact"]
        text, failed = self.call("forget", {"id": fact, "reason": "we moved to bun"})
        self.assertFalse(failed, text)
        self.assertEqual((self.log()[-1]["type"], self.log()[-1]["reason"]), ("fact.retired", "we moved to bun"))
        self.assertNotIn("pnpm", self.read(".facts", "FACTS.md"))
        self.assertTrue(self.call("forget", {"id": fact})[1])
        self.assertTrue(self.call("forget", {"id": "f-ffffffff"})[1])


class Recall(SessionCase):
    def test_a_later_session_brings_the_rule_back_with_who_when_and_why(self):
        self.remember_both()
        self.hook("SessionEnd", "A")
        self.assertIsNone(self.hook("SessionStart", "B", source="startup"))
        text = self.say("please install the lodash package", session="B")
        self.assertIn("Packages are installed with pnpm, never npm.", text)
        self.assertIn("Test Person", text)
        self.assertNotIn("Handlers", text)

    def test_a_folder_rule_comes_up_in_its_folder_only(self):
        self.remember_both()
        self.hook("SessionStart", "B", source="startup")
        self.assertEqual(self.say("rename the header component", session="B"), "")
        self.assertEqual(self.tool("Edit", {"file_path": self.path("web", "users.ts")}, session="B"), "")
        self.assertEqual(self.tool("Bash", {"command": "ls web"}, session="B"), "")
        text = self.tool("Read", {"file_path": self.path("api", "users.ts")}, session="B")
        self.assertIn("Handlers in api/ return Result and never throw. Why: The client retries on 500.", text)
        self.assertNotIn("pnpm", text)

    def test_each_fact_once_per_session_and_again_after_compaction(self):
        self.remember_both()
        self.hook("SessionStart", "B", source="startup")
        edit = {"file_path": self.path("api", "users.ts")}
        self.assertNotEqual(self.tool("Edit", edit, session="B"), "")
        self.assertEqual(self.tool("Edit", edit, session="B"), "")
        self.assertEqual(self.say("add a handler in api/orders.ts", session="B"), "")
        self.hook("SessionStart", "B", source="resume")
        self.assertEqual(self.tool("Edit", edit, session="B"), "")
        self.hook("SessionStart", "B", source="compact")
        self.assertNotEqual(self.tool("Edit", edit, session="B"), "")

    def test_always_on_facts_come_at_session_start_and_after_compaction(self):
        self.say(PNPM)
        self.call("remember", {"kind": "rule", "text": "Packages are installed with pnpm.", "quote": PNPM,
                               "always": True, "matchers": {"commands": ["npm"]}})
        for source in ("startup", "compact"):
            text = self.context(self.hook("SessionStart", "B", source=source))
            self.assertIn("Packages are installed with pnpm.", text)
        self.assertEqual(self.tool("Bash", {"command": "npm install"}, session="B"), "")

    def test_at_most_two_facts_per_event(self):
        self.say("we always lint. we always test. we always format.")
        for word in ("lint", "test", "format"):
            self.call("remember", {"kind": "rule", "text": "The code is always %sed before a commit." % word,
                                   "quote": "we always %s" % word, "matchers": {"keywords": ["commit"]}})
        self.hook("SessionStart", "B", source="startup")
        self.assertEqual(self.say("commit this", session="B").count("\n- "), 2)
        self.assertEqual(self.say("commit this", session="B").count("\n- "), 1)

    def test_a_subagent_gets_facts_but_does_not_use_up_the_main_session(self):
        self.remember_both()
        self.hook("SessionStart", "B", source="startup")
        edit = {"file_path": self.path("api", "users.ts")}
        self.assertNotEqual(self.tool("Edit", edit, session="B", agent_id="agent-1"), "")
        self.assertNotEqual(self.tool("Edit", edit, session="B"), "")


class Quiet(SessionCase):
    def test_a_session_that_remembers_nothing_leaves_nothing(self):
        self.hook("SessionStart", "A", source="startup")
        self.assertEqual(self.say("Read the README and tell me what this is."), "")
        self.assertEqual(self.run_git("status", "--porcelain", "--untracked-files=all"), "")
        self.assertTrue(os.path.exists(self.path(".facts", "local", "session", "A", "prompts.jsonl")))
        self.hook("SessionEnd", "A")
        self.assertFalse(os.path.exists(self.path(".facts")))

    def test_session_data_goes_at_session_end_and_facts_stay(self):
        self.remember_both()
        self.hook("SessionEnd", "A")
        self.assertEqual(os.listdir(self.path(".facts", "local", "session")), [])
        self.assertEqual(len(self.log()), 2)


if __name__ == "__main__":
    unittest.main()
