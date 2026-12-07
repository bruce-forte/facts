"""M4: replace, do not contradict. Look-alikes, `supersedes`, the undo, and the history."""
import os

import helper
from facts import gate, lifetime
from test_capture import FormCase
from test_hooks import PNPM

MOVED = "we moved to bun"
PNPM_FACT = {"kind": "rule", "text": "Packages are installed with pnpm, never npm.", "quote": PNPM,
             "matchers": {"commands": ["npm"], "keywords": ["install", "package"]}}
BUN_FACT = {"kind": "decision", "text": "Packages are installed with bun.", "quote": MOVED,
            "matchers": {"commands": ["npm", "pnpm"], "keywords": ["install", "package"]}}


def known(identity="f-00000001", **changes):
    fields = dict(fact=identity, kind="rule", text="Packages are installed with pnpm, never npm.",
                  matchers={"commands": ["npm"]}, ts="2026-12-01T10:00:00Z", status="active")
    fields.update(changes)
    return fields


class Alike(helper.ProjectCase):
    def alike(self, text, matchers=None, always=False, facts=None):
        return [fact["fact"] for fact in gate.alike(text, matchers or {}, always, facts or [known()])]

    def test_the_same_command_is_enough(self):
        self.assertEqual(self.alike("We use bun.", {"commands": ["npm install"]}), ["f-00000001"])
        self.assertEqual(self.alike("We use bun.", {"commands": ["pnpm"]}), [])

    def test_the_same_folder_needs_a_shared_word(self):
        facts = [known(text="Handlers in api/ return Result and never throw.", matchers={"paths": ["api/"]})]
        self.assertEqual(self.alike("Handlers in api/ may throw.", {"paths": ["api/users.ts"]}, facts=facts),
                         ["f-00000001"])
        self.assertEqual(self.alike("Files are indented with tabs.", {"paths": ["api/"]}, facts=facts), [])
        self.assertEqual(self.alike("Handlers are small.", {"paths": ["web/"]}, facts=facts), [])

    def test_a_shared_keyword_is_enough(self):
        facts = [known(matchers={"keywords": ["installing"]})]
        self.assertEqual(self.alike("We use bun.", {"keywords": ["install"]}, facts=facts), ["f-00000001"])

    def test_an_always_on_fact_overlaps_every_scope_and_needs_a_shared_word(self):
        facts = [known(always=True, matchers={})]
        self.assertEqual(self.alike("Packages come from bun.", always=True, facts=facts), ["f-00000001"])
        self.assertEqual(self.alike("Commits are signed.", always=True, facts=facts), [])
        # Seen in a live run: the replacement came as always-on, in other words.
        self.assertEqual(self.alike("This project uses Bun for package management and running scripts.",
                                    always=True, facts=[known(text="Packages are managed with pnpm, never npm.")]),
                         ["f-00000001"])

    def test_without_a_shared_scope_two_words_must_be_shared(self):
        self.assertEqual(self.alike("Packages are installed with bun.", {"keywords": ["bun"]}), ["f-00000001"])
        self.assertEqual(self.alike("Package management is done with bun.", {"keywords": ["bun"]},
                                    facts=[known(text="Packages are managed with pnpm.")]), ["f-00000001"])
        self.assertEqual(self.alike("Packages are published by hand.", {"keywords": ["publish"]}), [])

    def test_the_closest_comes_first(self):
        facts = [known("f-00000001", text="Tests are run with make.", matchers={"keywords": ["package"]}),
                 known("f-00000002")]
        self.assertEqual(self.alike("Packages are installed with bun.", {"keywords": ["package"]}, facts=facts),
                         ["f-00000002", "f-00000001"])


class Admit(helper.ProjectCase):
    def setUp(self):
        helper.ProjectCase.setUp(self)
        os.mkdir(self.path("api"))
        self.put(os.path.join("api", "users.ts"), "x\n")
        self.store_ = self.store()
        gate.save_prompt(self.store_, "s1", "we use pnpm, never npm. later: we moved to bun. use bun for now")

    def admit(self, facts=None, agent=False, **changes):
        context = {"typed": gate.prompts(self.store_, "s1"), "facts": [known()] if facts is None else facts,
                   "files": self.store_.files(), "agent": agent}
        return gate.admit(dict(BUN_FACT, **changes), context)

    def test_a_look_alike_holds_the_save_until_claude_says_which_it_is(self):
        decision = self.admit()
        self.assertEqual((decision.tier, [fact["fact"] for fact in decision.alike]), ("alike", ["f-00000001"]))
        self.assertIsNone(decision.fact)

    def test_a_replacement_in_the_persons_words_is_saved_without_a_directive_word(self):
        decision = self.admit(supersedes="f-00000001")
        self.assertEqual((decision.tier, decision.fact["supersedes"]), ("active", "f-00000001"))

    def test_none_makes_it_a_separate_fact_with_the_usual_tier(self):
        decision = self.admit(supersedes="none")
        self.assertEqual(decision.tier, "ask")   # "we moved to bun" has no directive word
        self.assertNotIn("supersedes", decision.fact)

    def test_only_a_current_fact_can_be_replaced(self):
        for wrong in ("f-99999999", "bun", 7):
            decision = self.admit(supersedes=wrong)
            self.assertEqual(decision.tier, "refuse", wrong)
        self.assertIn("No current fact has the id f-99999999", self.admit(supersedes="f-99999999").hint)

    def test_a_replacement_applies_where_the_old_fact_did_unless_told_otherwise(self):
        decision = self.admit(supersedes="`f-00000001`", matchers=None)
        self.assertEqual(decision.fact["matchers"], {"commands": ["npm"]})
        always = [known(always=True, matchers={})]
        decision = self.admit(always, supersedes="f-00000001", matchers=None)
        self.assertEqual((decision.tier, decision.fact.get("always"), "matchers" in decision.fact),
                         ("active", True, False))
        decision = self.admit(supersedes="f-00000001")
        self.assertEqual(decision.fact["matchers"], BUN_FACT["matchers"])

    def test_replacing_an_always_on_fact_does_not_count_it_against_the_limit(self):
        facts = [known("f-0000000%d" % number, text="Rule number %d." % number, always=True, matchers={})
                 for number in range(gate.ALWAYS_LIMIT)]
        self.assertEqual(self.admit(facts, supersedes="none", always=True, matchers=None).tier, "refuse")
        self.assertEqual(self.admit(facts, supersedes="f-00000003", always=True, matchers=None).tier, "active")

    def test_the_same_text_is_still_a_duplicate(self):
        decision = self.admit(text="Packages are installed with pnpm, never npm", quote="we use pnpm, never npm",
                              supersedes="f-00000001")
        self.assertEqual(decision.tier, "duplicate")

    def test_a_temporary_replacement_holds_for_the_session(self):
        decision = self.admit(quote="use bun for now", supersedes="f-00000001")
        self.assertEqual((decision.tier, decision.fact["lifetime"], decision.fact["supersedes"]),
                         ("active", {"type": "session"}, "f-00000001"))

    def test_a_subagent_replaces_nothing_by_itself(self):
        decision = self.admit(agent=True, supersedes="f-00000001")
        self.assertEqual((decision.tier, decision.fact["supersedes"]), ("pending", "f-00000001"))


class Fold(helper.ProjectCase):
    def add(self, identity, **changes):
        return self.store().append("fact.added", fact=identity, session=changes.pop("session", "A"),
                                   source="user-quote", **helper.fact(**changes))

    def current(self):
        return sorted(fact["fact"] for fact in self.store().current())

    def test_a_replacement_that_ends_by_itself_brings_the_old_fact_back(self):
        self.add("f-00000001")
        self.add("f-00000002", text="We use bun.", supersedes="f-00000001", lifetime={"type": "session"})
        self.assertEqual(self.current(), ["f-00000002"])
        self.store().append("fact.expired", fact="f-00000002", reason="it was for one session")
        self.assertEqual(self.current(), ["f-00000001"])

    def test_a_chain_keeps_only_the_last(self):
        self.add("f-00000001")
        self.add("f-00000002", text="We use bun.", supersedes="f-00000001")
        self.add("f-00000003", text="We use deno.", supersedes="f-00000002")
        self.assertEqual(self.current(), ["f-00000003"])
        self.store().append("fact.retired", fact="f-00000003", reason="undo")
        self.assertEqual(self.current(), ["f-00000002"])
        self.assertIn("We use bun.", self.read(".facts", "FACTS.md"))
        self.assertNotIn("never npm", self.read(".facts", "FACTS.md"))

    def test_the_sweep_says_which_fact_holds_again(self):
        self.add("f-00000001")
        self.add("f-00000002", text="We use bun.", supersedes="f-00000001", lifetime={"type": "session"})
        ended, _ = lifetime.sweep(self.store(), "B", "startup")
        self.assertEqual([(fact["fact"], fact["back"]["fact"]) for fact, _ in ended],
                         [("f-00000002", "f-00000001")])
        from facts import render
        self.assertEqual(render.ended(*ended[0]), '"We use bun." has ended: it was for one session. '
                                                  '"We use pnpm, never npm." holds again (f-00000001).')

    def test_the_sweep_also_ends_a_fact_that_came_back_past_its_time(self):
        self.add("f-00000001", text="Use port 3001.", lifetime={"type": "session"})
        self.add("f-00000002", text="Use port 3002.", supersedes="f-00000001", lifetime={"type": "session"})
        ended, _ = lifetime.sweep(self.store(), "B", "startup")
        self.assertEqual([fact["fact"] for fact, _ in ended], ["f-00000002", "f-00000001"])
        self.assertNotIn("back", ended[0][0])
        self.assertEqual(self.current(), [])


class Replace(FormCase):
    def pnpm(self):
        self.say(PNPM)
        text, failed = self.call("remember", PNPM_FACT)
        self.assertFalse(failed, text)
        return self.log()[0]["fact"]

    def test_we_moved_to_bun_replaces_the_pnpm_rule(self):
        self.start()
        old = self.pnpm()
        self.say(MOVED)
        text, failed, forms = self.ask("remember", BUN_FACT)
        self.assertEqual((failed, forms), (True, []))
        self.assertIn("Not saved yet. This current fact looks like the new one:", text)
        self.assertIn("Packages are installed with pnpm, never npm.", text)
        self.assertIn(old, text)
        self.assertEqual(len(self.log()), 1)

        text, failed, forms = self.ask("remember", dict(BUN_FACT, supersedes=old))
        self.assertEqual((failed, forms), (False, []), text)
        added = self.log()[-1]
        self.assertEqual((added["supersedes"], added["tier"], added["source"]), (old, "active", "user-quote"))
        self.assertIn('Replaced: "Packages are installed with pnpm, never npm." is now '
                      '"Packages are installed with bun."', text)
        self.assertIn('To undo: "forget %s".' % added["fact"], text)

        listed = self.read(".facts", "FACTS.md")
        self.assertIn("Packages are installed with bun.", listed)
        self.assertNotIn("pnpm, never npm", listed)
        self.assertEqual(listed.count("\n- "), 1)
        self.assertIn("replaced %s" % old, listed)
        self.assertNotIn("pnpm, never", self.call("list", {})[0])
        history, failed = self.call("list", {"history": True})
        self.assertFalse(failed)
        self.assertIn('"Packages are installed with pnpm, never npm."', history)
        self.assertIn('by "Packages are installed with bun." (%s)' % added["fact"], history)
        # The old rule is no longer brought up; the new one is.
        self.hook("SessionStart", "B", source="startup")
        recalled = self.tool("Bash", {"command": "npm install left-pad"}, session="B")
        self.assertIn("bun", recalled)
        self.assertNotIn("pnpm, never", recalled)

    def test_forget_on_the_replacement_is_the_undo(self):
        self.start()
        old = self.pnpm()
        self.say(MOVED)
        self.call("remember", dict(BUN_FACT, supersedes=old))
        new = self.log()[-1]["fact"]
        text, failed = self.call("forget", {"id": new})
        self.assertFalse(failed)
        self.assertIn('"Packages are installed with pnpm, never npm." holds again (%s).' % old, text)
        self.assertIn("pnpm, never npm", self.read(".facts", "FACTS.md"))
        self.assertNotIn("bun", self.read(".facts", "FACTS.md"))
        self.assertIn("ended by a person", self.call("list", {"history": True})[0])

    def test_a_separate_fact_stays_beside_the_old_one(self):
        self.start()
        self.pnpm()
        self.say("we never run npm audit in ci")
        fact = {"kind": "rule", "text": "npm audit is never run in CI.", "quote": "we never run npm audit in ci",
                "matchers": {"commands": ["npm audit"]}}
        text, failed = self.call("remember", fact)
        self.assertTrue(failed)
        text, failed = self.call("remember", dict(fact, supersedes="none"))
        self.assertFalse(failed, text)
        self.assertIn("Remembered:", text)
        self.assertNotIn("supersedes", self.log()[-1])
        self.assertEqual(self.read(".facts", "FACTS.md").count("\n- "), 2)

    def test_a_temporary_replacement_gives_the_old_rule_back_when_it_ends(self):
        self.start()
        old = self.pnpm()
        self.say("use bun for now")
        text, failed, forms = self.ask("remember", dict(BUN_FACT, quote="use bun for now", supersedes=old))
        self.assertEqual((failed, forms), (False, []), text)
        self.assertIn("Replaced for this session only:", text)
        self.assertNotIn("pnpm, never", self.read(".facts", "FACTS.md"))
        answer = self.hook("SessionStart", "B", source="startup")
        self.assertIn("holds again (%s)" % old, answer["systemMessage"])
        self.assertIn("holds again (%s)" % old, self.context(answer))
        self.assertIn("pnpm, never npm", self.read(".facts", "FACTS.md"))
        self.assertNotIn("bun", self.read(".facts", "FACTS.md"))

    def test_the_form_names_what_would_be_replaced(self):
        self.start()
        old = self.pnpm()
        said = "we never use anything but bun until deno is ready"
        self.say(said)
        lasting = dict(BUN_FACT, quote=said, text="Packages are installed with bun only.",
                       lifetime={"type": "permanent"}, supersedes=old)
        text, failed, forms = self.ask("remember", lasting, [{"result": {"action": "accept", "content": {
            "text": "Packages are installed with bun only.", "holds": "for good"}}}])
        self.assertFalse(failed, text)
        self.assertIn('Replaces: "Packages are installed with pnpm, never npm."', forms[0]["message"])
        self.assertIn("Replaced:", text)
        self.assertEqual([fact["text"] for fact in self.store().current()], ["Packages are installed with bun only."])

    def test_escape_leaves_the_old_rule_and_review_replaces_it_later(self):
        self.start()
        old = self.pnpm()
        said = "we never use anything but bun until deno is ready"
        self.say(said)
        lasting = dict(BUN_FACT, quote=said, text="Packages are installed with bun only.",
                       lifetime={"type": "permanent"}, supersedes=old)
        self.ask("remember", lasting, [{"result": {"action": "cancel"}}])
        self.assertEqual([fact["fact"] for fact in self.store().current()], [old])
        self.assertEqual(self.pending()[0]["fact"]["supersedes"], old)
        text, failed, forms = self.ask("review", {}, [{"result": {"action": "accept", "content": {}}}])
        self.assertIn('Replaces: "Packages are installed with pnpm, never npm."', forms[0]["message"])
        self.assertIn("Replaced:", text)
        self.assertEqual([fact["text"] for fact in self.store().current()], ["Packages are installed with bun only."])

    def test_the_nudge_fires_on_wording_of_a_change(self):
        self.assertIn("remember", self.say("btw we moved to bun last week"))


if __name__ == "__main__":
    import unittest
    unittest.main()
