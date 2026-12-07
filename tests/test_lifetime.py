"""M3: facts that end. The lifetime checks, the sweep at session start, and the form's Holds field."""
import json
import os
import shutil
import unittest

import helper
from facts import lifetime
from test_capture import FormCase

PORT = "use port 3001 for now"
PORT_FACT = {"kind": "decision", "text": "The dev server runs on port 3001.", "quote": PORT,
             "matchers": {"keywords": ["port"]}}
FREEZE = "leave pricing/ alone until the redesign branch is merged"
FREEZE_FACT = {"kind": "rule", "text": "The pricing/ folder is left alone.", "quote": FREEZE,
               "matchers": {"paths": ["pricing/"]}, "lifetime": {"type": "until-branch-merged", "value": "redesign"}}


class GitCase(helper.ProjectCase):
    git = True

    def setUp(self):
        helper.ProjectCase.setUp(self)
        os.mkdir(self.path("pricing"))
        self.put(os.path.join("pricing", "page.tsx"), "// TODO(redesign): new layout\n")
        self.commit("base")

    def commit(self, message):
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", message)

    def branch_with_a_commit(self, name="redesign"):
        self.run_git("checkout", "-q", "-b", name)
        self.put("new.txt", "new\n")
        self.commit("work on %s" % name)
        self.run_git("checkout", "-q", "main")

    def check(self, given, **more):
        return lifetime.check(given, self.store(), **more)

    def met(self, life, **fact):
        return lifetime.met(dict({"lifetime": life, "session": "A", "branch": "main"}, **fact), self.store(),
                            "B", today="2026-12-07")


class Check(GitCase):
    def test_nothing_given_is_permanent(self):
        self.assertEqual(self.check(None), ({"type": "permanent"}, None))
        self.assertEqual(self.check({"type": "session", "value": "x"}), ({"type": "session"}, None))

    def test_the_form_of_a_lifetime(self):
        for given in ("session", {"type": "forever"}, {"value": "x"}):
            self.assertIn("lifetime must be an object", self.check(given)[1])
        for given in ({"type": "ask"}, {"type": "until-date", "value": " "}, {"type": "ask", "value": "a\nb"}):
            self.assertIn("needs `value`", self.check(given)[1])

    def test_a_date_is_real_and_not_over(self):
        self.assertEqual(self.check({"type": "until-date", "value": "2026-12-07"}, today="2026-12-07"),
                         ({"type": "until-date", "value": "2026-12-07"}, None))
        self.assertIn("has passed", self.check({"type": "until-date", "value": "2026-12-06"}, today="2026-12-07")[1])
        for value in ("2026-02-30", "next friday", "2026-1-1"):
            self.assertIn("real date", self.check({"type": "until-date", "value": value})[1])

    def test_a_branch_must_be_there(self):
        given = {"type": "until-branch-merged", "value": "redesign"}
        self.assertIn("No branch named 'redesign'", self.check(given)[1])
        self.assertIn("not a branch name", self.check({"type": "until-branch-deleted", "value": "--all"})[1])
        self.branch_with_a_commit()
        stored, hint = self.check(given)
        self.assertIsNone(hint)
        self.assertEqual((stored["type"], stored["value"], "new" in stored), ("until-branch-merged", "redesign", False))
        self.assertRegex(stored["at"], "^[0-9a-f]{40}$")
        self.assertEqual(self.check({"type": "until-branch-deleted", "value": "redesign"}),
                         ({"type": "until-branch-deleted", "value": "redesign"}, None))
        self.assertIn("no main branch", self.check({"type": "until-branch-merged", "value": "main"})[1])

    def test_a_branch_with_nothing_of_its_own_is_marked_new(self):
        self.run_git("branch", "redesign")
        self.assertTrue(self.check({"type": "until-branch-merged", "value": "redesign"})[0]["new"])

    def test_outside_git_a_branch_cannot_be_watched(self):
        shutil.rmtree(self.path(".git"))
        self.assertIn("not a git repository", self.check({"type": "until-branch-merged", "value": "redesign"})[1])

    def test_a_path_and_a_text_must_be_there(self):
        self.assertEqual(self.check({"type": "until-path-gone", "value": "pricing/"}),
                         ({"type": "until-path-gone", "value": "pricing"}, None))
        self.assertIn("not in the project now", self.check({"type": "until-path-gone", "value": "billing"})[1])
        self.assertIn("relative", self.check({"type": "until-path-gone", "value": "../x"})[1])
        text = {"type": "until-text-gone", "value": "TODO(redesign)"}
        self.assertEqual(self.check(text), (text, None))
        self.assertEqual(self.check(dict(text, path="pricing/page.tsx")), (dict(text, path="pricing/page.tsx"), None))
        self.assertIn("was not found", self.check({"type": "until-text-gone", "value": "TODO(never)"})[1])
        self.assertIn("was not found", self.check(dict(text, path="README.md"))[1])


class Met(GitCase):
    def test_session(self):
        self.assertEqual(self.met({"type": "session"}), ("met", "it was for one session"))
        self.assertEqual(self.met({"type": "session"}, session="B")[0], "holds")
        fact = {"lifetime": {"type": "session"}, "session": "A"}
        for source in ("resume", "compact"):
            self.assertEqual(lifetime.met(fact, self.store(), "B", source)[0], "holds")

    def test_date_holds_through_its_day(self):
        self.assertEqual(self.met({"type": "until-date", "value": "2026-12-07"})[0], "holds")
        self.assertEqual(self.met({"type": "until-date", "value": "2026-12-06"}),
                         ("met", "the date 2026-12-06 has passed"))

    def test_branch_merged(self):
        self.branch_with_a_commit()
        life = self.check({"type": "until-branch-merged", "value": "redesign"})[0]
        self.assertEqual(self.met(life)[0], "holds")
        self.run_git("merge", "-q", "--no-ff", "-m", "merge", "redesign")
        self.assertEqual(self.met(life), ("met", "the branch redesign was merged into main"))

    def test_branch_merged_and_deleted_before_the_next_session(self):
        self.branch_with_a_commit()
        life = self.check({"type": "until-branch-merged", "value": "redesign"})[0]
        self.run_git("merge", "-q", "redesign")
        self.run_git("branch", "-q", "-d", "redesign")
        self.assertEqual(self.met(life)[0], "met")

    def test_branch_gone_and_not_merged_is_a_question(self):
        self.branch_with_a_commit()
        life = self.check({"type": "until-branch-merged", "value": "redesign"})[0]
        self.run_git("branch", "-q", "-D", "redesign")
        self.assertEqual(self.met(life), ("ask", "the branch redesign is no longer here; was it merged?"))

    def test_a_new_branch_is_not_merged_before_it_moved(self):
        self.run_git("branch", "redesign")
        life = self.check({"type": "until-branch-merged", "value": "redesign"})[0]
        self.put("more.txt", "main moves on\n")
        self.commit("main moves on")
        self.assertEqual(self.met(life)[0], "holds")
        self.run_git("checkout", "-q", "redesign")
        self.put("new.txt", "new\n")
        self.commit("work")
        self.run_git("checkout", "-q", "main")
        self.assertEqual(self.met(life)[0], "holds")
        self.run_git("merge", "-q", "-m", "merge", "redesign")
        self.assertEqual(self.met(life)[0], "met")

    def test_branch_deleted(self):
        self.branch_with_a_commit()
        life = {"type": "until-branch-deleted", "value": "redesign"}
        self.assertEqual(self.met(life)[0], "holds")
        self.run_git("branch", "-q", "-D", "redesign")
        self.assertEqual(self.met(life), ("met", "the branch redesign was deleted"))

    def test_path_gone(self):
        life = {"type": "until-path-gone", "value": "pricing"}
        self.assertEqual(self.met(life)[0], "holds")
        shutil.rmtree(self.path("pricing"))
        self.assertEqual(self.met(life), ("met", "pricing is gone"))

    def test_text_gone(self):
        anywhere = {"type": "until-text-gone", "value": "TODO(redesign)"}
        in_file = dict(anywhere, path="pricing/page.tsx")
        self.assertEqual((self.met(anywhere)[0], self.met(in_file)[0]), ("holds", "holds"))
        self.put(os.path.join("pricing", "page.tsx"), "// done\n")
        self.assertEqual(self.met(anywhere), ("met", '"TODO(redesign)" is gone from the project'))
        self.assertEqual(self.met(in_file), ("met", '"TODO(redesign)" is gone from pricing/page.tsx'))

    def test_the_log_itself_does_not_keep_a_text_alive(self):
        store = self.store()
        store.append("fact.added", fact="f-00000001", session="A", source="user-quote", **helper.fact(
            lifetime={"type": "until-text-gone", "value": "TODO(redesign)"}))
        self.put(os.path.join("pricing", "page.tsx"), "// done\n")
        self.assertEqual(self.met({"type": "until-text-gone", "value": "TODO(redesign)"})[0], "met")

    def test_text_outside_git(self):
        shutil.rmtree(self.path(".git"))
        life = {"type": "until-text-gone", "value": "TODO(redesign)"}
        self.assertEqual(self.met(life)[0], "holds")
        os.remove(self.path("pricing", "page.tsx"))
        self.assertEqual(self.met(life)[0], "met")

    def test_what_cannot_be_checked_is_a_question(self):
        self.assertEqual(self.met({"type": "ask", "value": "the vendor has answered"}),
                         ("ask", "has this happened: the vendor has answered?"))
        shutil.rmtree(self.path(".git"))
        self.assertEqual(self.met({"type": "until-branch-merged", "value": "redesign"})[0], "ask")


class Sweep(GitCase):
    def test_ends_what_is_over_and_asks_once_a_day(self):
        store = self.store()
        for number, life in enumerate(({"type": "permanent"}, {"type": "session"},
                                       {"type": "until-date", "value": "2026-12-01"},
                                       {"type": "ask", "value": "the vendor has answered"})):
            store.append("fact.added", fact="f-0000000%d" % number, session="A", source="user-quote",
                         **helper.fact(text="Fact number %d holds." % number, lifetime=life))
        ended, questions = lifetime.sweep(store, "B", "startup", today="2026-12-07")
        self.assertEqual([(fact["fact"], why) for fact, why in ended],
                         [("f-00000001", "it was for one session"), ("f-00000002", "the date 2026-12-01 has passed")])
        self.assertEqual([fact["fact"] for fact, _ in questions], ["f-00000003"])
        self.assertEqual(sorted(fact["fact"] for fact in store.current()), ["f-00000000", "f-00000003"])
        expired = [event for event in store.events() if event["type"] == "fact.expired"]
        self.assertEqual([(event["source"], event["session"]) for event in expired], [("system", "B")] * 2)
        self.assertEqual(lifetime.sweep(store, "C", "startup", today="2026-12-07")[0], [])
        self.assertEqual(len(lifetime.due(store, questions, "2026-12-07")), 1)
        self.assertEqual(lifetime.due(store, questions, "2026-12-07"), [])
        self.assertEqual(len(lifetime.due(store, questions, "2026-12-08")), 1)


class Sessions(FormCase):
    def setUp(self):
        FormCase.setUp(self)
        os.mkdir(self.path("pricing"))
        self.put(os.path.join("pricing", "page.tsx"), "x\n")
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", "pricing")

    def start_session(self, session, source="startup"):
        answer = self.hook("SessionStart", session, source=source) or {}
        return self.context(answer), answer.get("systemMessage", "")

    def facts_md(self):
        return self.read(".facts", "FACTS.md")

    def test_for_now_is_gone_in_the_next_session(self):
        self.start()
        self.say(PORT)
        text, failed, forms = self.ask("remember", PORT_FACT)
        self.assertFalse(failed, text)
        self.assertEqual(forms, [])
        self.assertIn('Remembered for this session only: "The dev server runs on port 3001."', text)
        self.assertIn("holds for this session only", self.facts_md())
        self.assertIn("port 3001", self.say("which port does the server use?"))
        # The same conversation, compacted: it still holds.
        self.assertEqual(self.start_session("A", "compact")[1], "")
        context, message = self.start_session("B")
        self.assertEqual(message, 'facts plugin: "The dev server runs on port 3001." has ended: '
                                  'it was for one session.')
        self.assertIn("no longer hold", context)
        self.assertNotIn("3001", self.facts_md())
        self.assertEqual([event["type"] for event in self.log()], ["fact.added", "fact.expired"])
        self.assertEqual(self.say("which port does the server use?", "B"), "")
        self.assertEqual(self.start_session("C"), ("", ""))

    def test_until_the_branch_is_merged(self):
        self.run_git("checkout", "-q", "-b", "redesign")
        self.put("new.txt", "new\n")
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", "redesign work")
        self.run_git("checkout", "-q", "main")
        self.start()
        self.say(FREEZE)
        text, failed, forms = self.ask("remember", FREEZE_FACT)
        self.assertFalse(failed, text)
        self.assertEqual(forms, [])
        self.assertIn("Remembered until the branch redesign is merged:", text)
        self.assertEqual(self.start_session("B"), ("", ""))
        self.assertIn("left alone", self.tool("Edit", {"file_path": self.path("pricing", "page.tsx")}, "B"))
        self.run_git("merge", "-q", "--no-ff", "-m", "merge redesign", "redesign")
        _, message = self.start_session("C")
        self.assertEqual(message, 'facts plugin: "The pricing/ folder is left alone." has ended: '
                                  'the branch redesign was merged into main.')
        self.assertEqual(self.tool("Edit", {"file_path": self.path("pricing", "page.tsx")}, "C"), "")
        self.assertEqual(self.log()[-1]["reason"], "the branch redesign was merged into main")

    def test_until_without_a_lifetime_is_sent_back(self):
        self.start()
        self.say(FREEZE)
        text, failed, _ = self.ask("remember", dict(FREEZE_FACT, lifetime=None))
        self.assertTrue(failed)
        self.assertIn("Say when it ends", text)
        text, failed, _ = self.ask("remember", dict(FREEZE_FACT, lifetime={
            "type": "until-branch-merged", "value": "nosuchbranch"}))
        self.assertIn("No branch named 'nosuchbranch'", text)
        self.assertFalse(self.has_log())

    def test_what_the_plugin_cannot_check_is_asked_at_session_start_once_a_day(self):
        said = "leave pricing/ alone until the vendor has answered"
        self.start()
        self.say(said)
        text, failed, _ = self.ask("remember", dict(FREEZE_FACT, quote=said, lifetime={
            "type": "ask", "value": "the vendor has answered"}))
        self.assertFalse(failed, text)
        self.assertIn("Remembered until the vendor has answered:", text)
        fact = self.log()[0]["fact"]
        context, message = self.start_session("B")
        self.assertIn('- "The pricing/ folder is left alone." (%s): has this happened: the vendor has answered?' % fact,
                      context)
        self.assertIn("call `forget`", context)
        self.assertEqual(message, "")
        self.assertEqual(self.start_session("C"), ("", ""))

    def test_the_form_lets_the_person_choose_how_long_it_holds(self):
        said = "i think we should leave pricing/ alone until the redesign"
        self.start()
        self.say(said)
        proposal = dict(FREEZE_FACT, quote=said, lifetime={"type": "ask", "value": "the redesign is done"})
        # No directive word, but a stated end: kept without a form.
        text, failed, forms = self.ask("remember", proposal)
        self.assertEqual((failed, forms), (False, []))
        # Proposed as lasting although they said "until": the person decides.
        lasting = dict(proposal, text="Nobody touches pricing/.", lifetime={"type": "permanent"}, supersedes="none")
        text, failed, forms = self.ask("remember", lasting, [{"result": {"action": "accept", "content": {
            "text": "Nobody touches pricing/.", "holds": "for this session only"}}}])
        self.assertFalse(failed, text)
        holds = forms[0]["requestedSchema"]["properties"]["holds"]
        self.assertEqual((holds["enum"], holds["default"]), (["for good", "for this session only"], "for good"))
        self.assertIn('You said "until"', forms[0]["message"])
        self.assertIn("Remembered for this session only:", text)
        added = [event for event in self.log() if event["type"] == "fact.added"]
        self.assertEqual(added[-1]["lifetime"], {"type": "session"})

    def test_a_vague_remark_can_be_kept_for_good_or_for_the_session(self):
        said = "i think we should keep handlers small"
        small = {"kind": "rule", "text": "Handlers are kept small.", "quote": said,
                 "matchers": {"keywords": ["handler"]}, "lifetime": {"type": "until-date", "value": "2999-01-31"}}
        self.start()
        self.say(said)
        text, failed, forms = self.ask("remember", small, [{"result": {"action": "accept", "content": {
            "text": "Handlers are kept small."}}}])
        self.assertFalse(failed, text)
        holds = forms[0]["requestedSchema"]["properties"]["holds"]
        self.assertEqual(holds["enum"], ["for good", "for this session only", "until 2999-01-31"])
        self.assertEqual(holds["default"], "until 2999-01-31")
        self.assertEqual(self.log()[0]["lifetime"], {"type": "until-date", "value": "2999-01-31"})

    def test_a_session_remark_said_again_is_offered_for_good(self):
        self.start()
        self.say(PORT)
        self.ask("remember", PORT_FACT)
        self.start_session("B")
        self.say(PORT, "B")
        text, failed, forms = self.ask("remember", PORT_FACT, [{"result": {"action": "accept", "content": {
            "text": PORT_FACT["text"], "holds": "for good"}}}], session="B")
        self.assertFalse(failed, text)
        self.assertIn("You said this in an earlier session too.", forms[0]["message"])
        self.assertEqual(forms[0]["requestedSchema"]["properties"]["holds"]["default"], "for good")
        self.assertIn('Remembered: "The dev server runs on port 3001."', text)
        self.assertEqual(self.start_session("C")[1], "")
        self.assertIn("3001", self.facts_md())

    def test_saying_no_to_that_offer_keeps_it_for_the_session(self):
        self.start()
        self.say(PORT)
        self.ask("remember", PORT_FACT)
        self.start_session("B")
        self.say(PORT, "B")
        text, failed, forms = self.ask("remember", PORT_FACT, [{"result": {"action": "decline"}}], session="B")
        self.assertFalse(failed, text)
        self.assertEqual(len(forms), 1)
        self.assertIn("Remembered for this session only:", text)
        self.assertIn("has ended", self.start_session("C")[1])

    def test_review_drops_a_remark_whose_time_is_over(self):
        said = "i think we should keep handlers small"
        small = {"kind": "rule", "text": "Handlers are kept small.", "quote": said,
                 "matchers": {"keywords": ["handler"]}}
        self.start()
        self.say(said)
        self.ask("remember", small, [{"result": {"action": "cancel"}}])
        waiting = self.pending()
        waiting[0]["fact"]["lifetime"] = {"type": "session"}
        with open(self.path(".facts", "local", "pending.jsonl"), "w", encoding="utf-8") as handle:
            handle.write(json.dumps(waiting[0]) + "\n")
        self.start_session("B")
        text, failed, forms = self.ask("review", {}, session="B")
        self.assertEqual((failed, forms), (False, []))
        self.assertIn('Dropped: "Handlers are kept small.". Its time is over.', text)
        self.assertEqual(self.pending(), [])


if __name__ == "__main__":
    unittest.main()
