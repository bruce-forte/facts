"""M2: the form for doubtful remarks, the pending list, /facts:review, the nudge and the reminder."""
import json
import os
import unittest

import helper
from test_hooks import PNPM, TOOL, SessionCase

VAGUE = "i think we should keep handlers small"
SMALL = {"kind": "rule", "text": "Handlers are kept small.", "quote": VAGUE, "matchers": {"keywords": ["handler"]}}
CLEAR = {"kind": "rule", "text": "Packages are installed with pnpm, never npm.", "quote": PNPM,
         "matchers": {"commands": ["npm"]}}
ACCEPT = {"action": "accept", "content": {"text": "Handlers are kept small.", "why": ""}}
DECLINE = {"action": "decline"}
ESCAPE = {"action": "cancel"}


def remark(number):
    quote = "i think number %d would be nice to have" % number
    return quote, {"kind": "decision", "text": "Number %d is nice to have." % number, "quote": quote,
                   "matchers": {"keywords": ["number"]}}


class FormCase(SessionCase):
    def start(self, elicitation=True):
        capabilities = {"elicitation": {"form": {}, "url": {}}} if elicitation else {}
        self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": capabilities})
        self.rpc("notifications/initialized", notification=True)

    def write(self, message):
        self.server.stdin.write(json.dumps(message) + "\n")
        self.server.stdin.flush()

    def read_message(self):
        return json.loads(self.server.stdout.readline())

    def ask(self, name, arguments, answers=(), session="A", during=None, **fields):
        """A tool call during which forms may open. Each form gets the next of `answers`.

        Returns (text, failed, the forms as they were shown).
        """
        answer = self.hook("PreToolUse", session, tool_name=TOOL + name, tool_input=arguments, **fields)
        self.assertEqual(answer["hookSpecificOutput"]["permissionDecision"], "allow")
        self.calls += 1
        call = self.calls
        self.write({"jsonrpc": "2.0", "id": call, "method": "tools/call",
                    "params": {"name": name, "arguments": arguments}})
        answers = list(answers)
        forms = []
        while True:
            message = self.read_message()
            if message.get("method") == "elicitation/create":
                forms.append(message["params"])
                if during is not None:
                    during(call)
                    during = None
                reply = answers.pop(0)
                if reply is not None:
                    self.write(dict({"jsonrpc": "2.0", "id": message["id"]}, **reply))
                continue
            self.assertEqual(message["id"], call)
            return message["result"]["content"][0]["text"], message["result"]["isError"], forms

    def pending(self):
        try:
            return [json.loads(line) for line in self.read(".facts", "local", "pending.jsonl").splitlines()]
        except OSError:
            return []

    def has_log(self):
        return os.path.exists(self.path(".facts", "events.jsonl"))


class Form(FormCase):
    def test_a_vague_remark_opens_the_form_and_accept_saves_the_edited_text(self):
        self.start()
        self.say(VAGUE)
        text, failed, forms = self.ask("remember", SMALL, [{"result": {"action": "accept", "content": {
            "text": "Handlers stay under 40 lines.", "why": "They are read on call."}}}])
        self.assertFalse(failed, text)
        self.assertEqual(len(forms), 1)
        self.assertIn('You said: "%s"' % VAGUE, forms[0]["message"])
        self.assertIn("Applies: about `handler`", forms[0]["message"])
        properties = forms[0]["requestedSchema"]["properties"]
        self.assertEqual(properties["text"]["default"], "Handlers are kept small.")
        self.assertNotIn("default", properties["why"])
        added, confirmed = self.log()
        self.assertEqual((added["type"], added["tier"], added["text"], added["reason"], added["source"]),
                         ("fact.added", "pending", "Handlers stay under 40 lines.", "They are read on call.",
                          "user-quote"))
        self.assertEqual((confirmed["type"], confirmed["fact"], confirmed["session"]),
                         ("fact.confirmed", added["fact"], "A"))
        self.assertIn('Remembered: "Handlers stay under 40 lines."', text)
        self.assertIn("Handlers stay under 40 lines. Why: They are read on call.", self.read(".facts", "FACTS.md"))
        self.assertEqual(self.pending(), [])

    def test_decline_saves_nothing_and_it_is_not_offered_again(self):
        self.start()
        self.say(VAGUE)
        text, failed, forms = self.ask("remember", SMALL, [{"result": DECLINE}])
        self.assertFalse(failed)
        self.assertIn("said no", text)
        self.assertFalse(self.has_log())
        self.assertEqual(self.pending(), [])
        text, failed, forms = self.ask("remember", dict(SMALL, text="Handlers are small."))
        self.assertTrue(failed)
        self.assertEqual(forms, [])
        self.assertIn("already said no", text)

    def test_escape_keeps_it_for_later(self):
        self.start()
        self.say(VAGUE)
        text, failed, forms = self.ask("remember", SMALL, [{"result": ESCAPE}])
        self.assertFalse(failed)
        self.assertIn('Kept for later: "Handlers are kept small."', text)
        self.assertFalse(self.has_log())
        self.assertEqual([item["fact"]["text"] for item in self.pending()], ["Handlers are kept small."])
        self.assertEqual(self.run_git("status", "--porcelain"), "")
        # Asked again in the same session: it waits, and no second form opens.
        text, failed, forms = self.ask("remember", SMALL)
        self.assertEqual((failed, forms), (False, []))
        self.assertIn("already waits", text)
        # It outlives the session, and the next one says so.
        self.hook("SessionEnd", "A")
        answer = self.hook("SessionStart", "B", source="startup")
        self.assertEqual(answer, {"systemMessage": "facts plugin: 1 remark waits for your yes or no. "
                                                   "Type /facts:review."})
        self.assertIsNone(self.hook("SessionStart", "B", source="compact"))
        self.assertIn("1 remark waits", self.call("list", {}, session="B")[0])

    def test_an_answer_that_is_not_an_answer_is_later(self):
        self.start()
        self.say(VAGUE)
        for reply in ({"error": {"code": -32603, "message": "no"}}, {"result": {"action": "accept-ish"}}):
            text, failed, forms = self.ask("remember", SMALL, [reply])
            self.assertFalse(self.has_log())
        self.assertEqual(len(self.pending()), 1)

    def test_an_edit_that_cannot_be_stored_leaves_the_remark_waiting(self):
        self.start()
        self.say(VAGUE)
        text, failed, forms = self.ask("remember", SMALL, [{"result": {"action": "accept", "content": {
            "text": "Handlers are small. Tests too."}}}])
        self.assertIn("more than one sentence", text)
        self.assertFalse(self.has_log())
        self.assertEqual(len(self.pending()), 1)

    def test_at_most_three_forms_nobody_asked_for(self):
        self.start()
        shown = 0
        for number in range(4):
            quote, arguments = remark(number)
            self.say(quote)
            text, failed, forms = self.ask("remember", arguments, [{"result": ESCAPE}])
            shown += len(forms)
        self.assertEqual(shown, 3)
        self.assertIn("3 forms were already shown", text)
        self.assertEqual(len(self.pending()), 4)

    def test_without_forms_a_doubtful_remark_waits(self):
        self.start(elicitation=False)
        self.say(VAGUE)
        text, failed, forms = self.ask("remember", SMALL)
        self.assertEqual((failed, forms), (False, []))
        self.assertEqual(len(self.pending()), 1)
        text, failed, forms = self.ask("review", {})
        self.assertIn("cannot open here", text)
        self.assertIn("Handlers are kept small.", text)

    def test_a_subagent_gets_a_waiting_remark_at_best(self):
        self.start()
        self.say(PNPM)
        text, failed, forms = self.ask("remember", CLEAR, agent_id="agent-1")
        self.assertEqual((failed, forms), (False, []))
        self.assertIn("subagent", text)
        self.assertFalse(self.has_log())
        self.assertEqual(len(self.pending()), 1)

    def test_a_clear_rule_needs_no_form(self):
        self.start()
        self.say(PNPM)
        text, failed, forms = self.ask("remember", CLEAR)
        self.assertEqual((failed, forms), (False, []))
        self.assertEqual([event["tier"] for event in self.log()], ["active"])
        self.assertNotIn("Ask the person why", text)

    def test_the_server_keeps_serving_while_a_form_is_open(self):
        self.start()
        self.say(VAGUE)
        seen = []

        def during(call):
            self.write({"jsonrpc": "2.0", "id": "p1", "method": "ping"})
            seen.append(self.read_message())
            self.write({"jsonrpc": "2.0", "id": "late", "method": "tools/list"})

        text, failed, forms = self.ask("remember", SMALL, [{"result": ACCEPT}], during=during)
        self.assertEqual(seen, [{"jsonrpc": "2.0", "id": "p1", "result": {}}])
        self.assertEqual(len(self.log()), 2)
        late = self.read_message()
        self.assertEqual((late["id"], len(late["result"]["tools"])), ("late", 4))

    def test_a_cancelled_call_closes_the_form_as_later(self):
        self.start()
        self.say(VAGUE)

        def during(call):
            self.write({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": call}})

        text, failed, forms = self.ask("remember", SMALL, [None], during=during)
        self.assertEqual(len(self.pending()), 1)
        self.assertFalse(self.has_log())


class Review(FormCase):
    def wait(self, count):
        for number in range(count):
            quote, arguments = remark(number)
            self.say(quote)
            self.ask("remember", arguments, [{"result": ESCAPE}])

    def test_review_walks_the_waiting_remarks(self):
        self.start()
        self.wait(3)
        self.hook("SessionEnd", "A")
        self.hook("SessionStart", "B", source="startup")
        text, failed, forms = self.ask("review", {}, [
            {"result": {"action": "accept", "content": {"text": "Number 0 is a must."}}},
            {"result": DECLINE}, {"result": ESCAPE}], session="B")
        self.assertFalse(failed, text)
        self.assertEqual(len(forms), 3)
        lines = text.splitlines()[1:]
        self.assertIn('Remembered: "Number 0 is a must."', lines[0])
        self.assertEqual(lines[1], 'Declined: "Number 1 is nice to have.". It will not be offered again.')
        self.assertEqual(lines[2], "1 still waits: /facts:review.")
        self.assertEqual([item["fact"]["text"] for item in self.pending()], ["Number 2 is nice to have."])
        self.assertEqual([(event["type"], event["session"]) for event in self.log()],
                         [("fact.added", "B"), ("fact.confirmed", "B")])
        # Review forms are asked for: they do not use up the three.
        text, failed, forms = self.ask("review", {}, [{"result": ACCEPT}], session="B")
        self.assertEqual(len(forms), 1)
        self.assertEqual(self.pending(), [])
        self.assertEqual(self.ask("review", {}, session="B")[0], "Nothing waits for review.")

    def test_review_drops_what_no_longer_fits_the_project(self):
        self.start()
        self.say("i think the handlers in api/ would be nicer small")
        self.ask("remember", {"kind": "rule", "text": "Handlers in api/ are small.", "matchers": {"paths": ["api/"]},
                              "quote": "the handlers in api/ would be nicer small"}, [{"result": ESCAPE}])
        self.wait(1)
        self.run_git("rm", "-rq", "api")
        self.run_git("commit", "-qm", "no api")
        # The same fact arrived another way, say with a merge.
        self.store().append("fact.added", fact="f-00000001", source="user-quote", **helper.fact(text="number 0 is nice to have"))
        text, failed, forms = self.ask("review", {})
        self.assertEqual(forms, [])
        self.assertIn("no longer in the project", text)
        self.assertIn("It is already known.", text)
        self.assertEqual(self.pending(), [])

    def test_the_skill_names_the_tool(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "solution", "skills",
                               "review", "SKILL.md")) as handle:
            text = handle.read()
        self.assertTrue(text.startswith("---\nname: review\n"))
        self.assertIn(TOOL + "review", text)


class Why(FormCase):
    def test_by_default_a_rule_without_a_reason_is_just_saved(self):
        self.start()
        self.say(PNPM)
        text, failed, forms = self.ask("remember", CLEAR)
        self.assertEqual(forms, [])
        self.assertEqual(len(text.splitlines()), 2)

    def test_a_reason_said_later_is_added(self):
        self.start()
        self.say(PNPM)
        self.ask("remember", CLEAR)
        self.say("because the lockfile is pnpm's")
        text, failed, forms = self.ask("remember", dict(CLEAR, reason="the lockfile is pnpm's"))
        self.assertFalse(failed, text)
        self.assertIn("Reason added", text)
        added, confirmed = self.log()
        self.assertEqual((confirmed["type"], confirmed["fact"], confirmed["reason"]),
                         ("fact.confirmed", added["fact"], "the lockfile is pnpm's"))
        self.assertIn("never npm. Why: the lockfile is pnpm's", self.read(".facts", "FACTS.md"))
        self.assertIn("Already known", self.ask("remember", dict(CLEAR, reason="another one"))[0])

    def test_set_to_ask_claude_is_told_to_ask_once(self):
        self.environ = {"CLAUDE_PLUGIN_OPTION_WHY": "ask"}
        self.start()
        self.say(PNPM + ". handlers never throw")
        text, failed, forms = self.ask("remember", CLEAR)
        self.assertEqual(forms, [])
        self.assertIn("Ask the person why, once", text)
        text, failed, forms = self.ask("remember", {
            "kind": "rule", "text": "Handlers never throw.", "quote": "handlers never throw",
            "reason": "The client retries.", "matchers": {"keywords": ["handler"]}})
        self.assertNotIn("Ask the person why", text)

    def test_set_to_form_the_form_asks_for_the_why(self):
        self.environ = {"CLAUDE_PLUGIN_OPTION_WHY": "form"}
        self.start()
        self.say(PNPM)
        for _ in range(4):  # the person asked for these forms: no limit of three
            text, failed, forms = self.ask("remember", CLEAR, [{"result": ESCAPE}])
            self.assertEqual(len(forms), 1)
        text, failed, forms = self.ask("remember", CLEAR, [{"result": {"action": "accept", "content": {
            "text": CLEAR["text"], "why": "The lockfile is pnpm's."}}}])
        self.assertEqual(self.log()[0]["reason"], "The lockfile is pnpm's.")
        self.assertEqual(self.pending(), [])

    def test_an_unknown_setting_is_the_default(self):
        self.environ = {"CLAUDE_PLUGIN_OPTION_WHY": "${user_config.why}"}
        self.start()
        self.say(PNPM)
        text, failed, forms = self.ask("remember", CLEAR)
        self.assertEqual((forms, len(text.splitlines())), ([], 2))


class Nudge(FormCase):
    def stop(self, **fields):
        return self.context(self.hook("Stop", "A", **fields))

    def test_rule_wording_brings_remember_to_mind(self):
        text = self.say(PNPM)
        self.assertIn('it says "we use"', text)
        self.assertIn("call `remember` now", text)
        self.assertEqual(self.say("read the README and tell me what this is"), "")
        text = self.say("use port 3001 for now, never 3000")
        self.assertIn('this message says "for now"', text)
        self.assertIn("`lifetime`", text)
        self.assertEqual(self.context(self.hook("Stop", "A")), "")
        self.assertEqual(self.say('<task-notification>we always squash</task-notification>'), "")

    def test_one_reminder_when_a_nudged_turn_ends_without_a_call(self):
        self.say(PNPM)
        text = self.stop()
        self.assertIn("`remember` was not called", text)
        self.assertEqual(self.stop(stop_hook_active=True), "")
        self.assertEqual(self.stop(), "")
        self.say(PNPM)
        self.assertEqual(self.stop(stop_hook_active=True), "")
        self.assertNotEqual(self.stop(), "")

    def test_no_reminder_after_a_call_even_a_refused_one(self):
        self.start()
        self.say(PNPM)
        text, failed, forms = self.ask("remember", dict(CLEAR, quote="we always use yarn"))
        self.assertTrue(failed)
        self.assertEqual(self.stop(), "")

    def test_no_reminder_for_weak_wording_or_a_question_or_another_tool(self):
        self.assertNotEqual(self.say("which command would you run? do not run it"), "")
        self.assertEqual(self.stop(), "")
        self.assertNotEqual(self.say("do we always squash commits?"), "")
        self.assertEqual(self.stop(), "")
        self.say(PNPM)
        self.call("list", {})
        self.assertNotEqual(self.stop(), "")
        self.say(PNPM)
        self.say("thanks")
        self.assertEqual(self.stop(), "")

    def test_a_subagent_stopping_is_not_the_turn_ending(self):
        self.say(PNPM)
        self.assertEqual(self.stop(agent_id="agent-1"), "")
        self.assertNotEqual(self.stop(), "")


if __name__ == "__main__":
    unittest.main()
