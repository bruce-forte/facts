import os

import helper
from facts import gate

SAID = "ok. we use pnpm, never npm. and in `api/` handlers return Result, never throw, because the client retries on 500"


def candidate(**changes):
    fields = dict(kind="rule", text="Packages are installed with pnpm, never npm.", quote="we use pnpm, never npm",
                  matchers={"commands": ["npm"], "keywords": ["install"]})
    fields.update(changes)
    return fields


class GateCase(helper.ProjectCase):
    def setUp(self):
        helper.ProjectCase.setUp(self)
        os.mkdir(self.path("api"))
        self.put(os.path.join("api", "users.ts"), "x\n")
        self.store_ = self.store()
        gate.save_prompt(self.store_, "s1", SAID)

    def context(self, **changes):
        context = {"typed": gate.prompts(self.store_, "s1"), "facts": [], "files": self.store_.files(), "agent": False}
        context.update(changes)
        return context

    def admit(self, context=None, **changes):
        return gate.admit(candidate(**changes), context or self.context())


class Quote(GateCase):
    def test_a_clear_fact_is_active_with_the_user_as_source(self):
        decision = self.admit(reason="The lockfile is pnpm's.")
        self.assertEqual((decision.tier, decision.source), ("active", "user-quote"))
        self.assertEqual(decision.fact, {
            "kind": "rule", "text": "Packages are installed with pnpm, never npm.", "quote": "we use pnpm, never npm",
            "lifetime": {"type": "permanent"}, "tier": "active", "reason": "The lockfile is pnpm's.",
            "matchers": {"commands": ["npm"], "keywords": ["install"]}})

    def test_quote_matches_whatever_the_case_spacing_quotes_or_backticks(self):
        decision = self.admit(text="Handlers in api/ return Result and never throw.",
                              quote="In api/  handlers return Result, never throw", matchers={"paths": ["api/"]})
        self.assertEqual(decision.tier, "active")

    def test_words_the_person_never_typed_are_refused(self):
        decision = self.admit(quote="we always deploy on Fridays", text="Deploys happen on Fridays.")
        self.assertEqual(decision.tier, "refuse")
        self.assertIn("not found in what the person typed", decision.hint)

    def test_another_session_does_not_count(self):
        decision = self.admit(self.context(typed=gate.prompts(self.store_, "s2")))
        self.assertEqual(decision.tier, "refuse")

    def test_quote_must_be_a_few_words(self):
        self.assertIn("at least 3 words", self.admit(quote="never npm").hint)
        self.assertIn("quote is missing", self.admit(quote="  ").hint)

    def test_fact_must_share_a_word_with_the_quote(self):
        decision = self.admit(text="Deploys happen on Fridays.")
        self.assertIn("does not share a word", decision.hint)

    def test_a_passing_remark_is_for_the_person_to_decide(self):
        gate.save_prompt(self.store_, "s1", "the client retries on 500 quite often")
        decision = self.admit(quote="the client retries on 500", text="The client retries on 500.")
        self.assertEqual((decision.tier, decision.source), ("ask", "user-quote"))
        self.assertEqual(decision.fact["text"], "The client retries on 500.")

    def test_a_temporary_remark_with_no_stated_end_holds_for_the_session(self):
        gate.save_prompt(self.store_, "s1", "use port 3001 for now")
        decision = self.admit(quote="use port 3001 for now", text="The port is 3001.",
                              matchers={"keywords": ["port"]})
        self.assertEqual((decision.tier, decision.fact["lifetime"]), ("active", {"type": "session"}))
        # Saying "permanent" does not make "for now" last.
        decision = self.admit(quote="use port 3001 for now", text="The port is 3001.",
                              matchers={"keywords": ["port"]}, lifetime={"type": "permanent"})
        self.assertEqual((decision.tier, decision.fact["lifetime"]), ("active", {"type": "session"}))

    def test_until_needs_its_end_stated(self):
        said = "leave api/ alone until the vendor has answered"
        gate.save_prompt(self.store_, "s1", said)
        fields = dict(quote=said, text="The api/ folder is left alone.", matchers={"paths": ["api/"]})
        decision = self.admit(**fields)
        self.assertEqual(decision.tier, "refuse")
        self.assertIn("Say when it ends in `lifetime`", decision.hint)
        decision = self.admit(lifetime={"type": "ask", "value": "the vendor has answered"}, **fields)
        self.assertEqual((decision.tier, decision.fact["lifetime"]),
                         ("active", {"type": "ask", "value": "the vendor has answered"}))
        self.assertIn("lifetime must be an object", self.admit(lifetime={"type": "forever"}, **fields).hint)

    def test_until_in_a_rule_proposed_as_lasting_is_for_the_person_to_decide(self):
        said = "we never merge until the checks are green"
        gate.save_prompt(self.store_, "s1", said)
        decision = self.admit(quote=said, text="Nothing is merged until the checks are green.",
                              matchers={"keywords": ["merge"]}, lifetime={"type": "permanent"})
        self.assertEqual((decision.tier, decision.fact["lifetime"]), ("ask", {"type": "permanent"}))
        self.assertIn('You said "until"', decision.hint)

    def test_a_lifetime_without_a_temporary_word_changes_nothing_else(self):
        decision = self.admit(lifetime={"type": "until-date", "value": "2999-01-31"})
        self.assertEqual((decision.tier, decision.fact["lifetime"]),
                         ("active", {"type": "until-date", "value": "2999-01-31"}))

    def test_a_session_remark_said_in_an_earlier_session_too(self):
        gate.save_prompt(self.store_, "s1", "use port 3001 for now")
        fields = dict(quote="use port 3001 for now", text="The port is 3001.", matchers={"keywords": ["port"]})
        self.assertFalse(self.admit(**fields).again)
        before = [{"text": "the port is 3001", "quote": "something else"}]
        self.assertTrue(self.admit(self.context(ended=before), **fields).again)

    def test_a_subagent_gets_a_pending_fact_at_best(self):
        self.assertEqual(self.admit(self.context(agent=True)).tier, "pending")
        self.assertEqual(self.admit(self.context(agent=True), quote="we always deploy on Fridays").tier, "refuse")

    def test_a_prompt_with_a_secret_backs_no_quote(self):
        gate.save_prompt(self.store_, "s1", "we always use the key %s in tests" % helper.FAKE_KEY)
        self.assertNotIn(helper.FAKE_KEY[:12], self.read(".facts", "local", "session", "s1", "prompts.jsonl"))
        decision = self.admit(quote="we always use the key", text="Tests use the key.")
        self.assertEqual(decision.tier, "refuse")


class StoredForm(GateCase):
    def test_text_is_one_short_sentence(self):
        self.assertIn("text is missing", self.admit(text=" ").hint)
        self.assertIn("at most 200", self.admit(text="pnpm " * 50).hint)

    def test_text_is_one_sentence(self):
        self.assertIn("one sentence", self.admit(text="Packages are installed with pnpm. Never use npm.").hint)
        self.assertIn("one sentence", self.admit(text="Use pnpm! npm is out").hint)
        for text in ("Packages (e.g. lodash) are installed with pnpm v9.1, never npm.",
                     "Packages are installed with pnpm, i.e. never with npm etc. or yarn."):
            self.assertEqual(self.admit(text=text).tier, "active", text)

    def test_a_reason_the_person_gave_must_be_carried(self):
        changes = dict(text="Handlers in api/ return Result and never throw.", matchers={"paths": ["api/"]},
                       quote="in api/ handlers return Result, never throw, because the client retries on 500")
        decision = self.admit(**changes)
        self.assertEqual(decision.tier, "refuse")
        self.assertIn("'because'", decision.hint)
        decision = self.admit(reason="the client retries on 500", **changes)
        self.assertEqual((decision.tier, decision.fact["reason"]), ("active", "the client retries on 500"))

    def test_a_reason_given_later_is_added_to_the_known_fact(self):
        known = dict(candidate(), fact="f-00000001")
        decision = self.admit(self.context(facts=[known]), reason="The lockfile is pnpm's.")
        self.assertEqual((decision.tier, decision.reason, decision.fact["fact"]),
                         ("amend", "The lockfile is pnpm's.", "f-00000001"))
        known["reason"] = "CI caches the pnpm store."
        self.assertEqual(self.admit(self.context(facts=[known]), reason="The lockfile is pnpm's.").tier, "duplicate")
        del known["reason"]
        self.assertEqual(self.admit(self.context(facts=[known], agent=True), reason="x y").tier, "duplicate")

    def test_a_fact_needs_a_scope(self):
        self.assertIn("Say where the fact applies", self.admit(matchers=None).hint)
        self.assertEqual(self.admit(matchers=None, always=True).fact["always"], True)
        self.assertEqual(self.admit(matchers={"paths": [], "keywords": None}, always=True).tier, "active")

    def test_paths_are_relative_and_exist(self):
        for path in ("/etc/passwd", "../other", "api/../../x", "~/notes"):
            self.assertIn("relative to the top", self.admit(matchers={"paths": [path]}).hint, path)
        self.assertIn("matches no file", self.admit(matchers={"paths": ["server/**"]}).hint)
        self.assertEqual(self.admit(matchers={"paths": ["api/**", "*.ts"]}).tier, "active")

    def test_a_folder_the_person_named_must_be_a_path_matcher(self):
        changes = dict(text="Handlers in api/ return Result and never throw.",
                       quote="in `api/` handlers return Result, never throw")
        decision = self.admit(matchers={"keywords": ["handler"]}, **changes)
        self.assertEqual(decision.tier, "refuse")
        self.assertIn("`api`", decision.hint)
        self.assertIn("matchers.paths", decision.hint)
        self.assertEqual(self.admit(matchers={"paths": ["api/**"]}, **changes).tier, "active")
        self.assertEqual(gate.named_paths("never touch lib/ or and/or docs", ["api/users.ts"]), [])

    def test_matcher_shape(self):
        self.assertIn("Unknown matcher", self.admit(matchers={"anchors": ["x"]}).hint)
        self.assertIn("list of strings", self.admit(matchers={"keywords": "install"}).hint)
        self.assertIn("at most 10", self.admit(matchers={"keywords": ["k%d" % n for n in range(11)]}).hint)
        self.assertIn("must be an object", self.admit(matchers=["api/"]).hint)

    def test_the_same_fact_twice_is_a_duplicate(self):
        known = dict(candidate(), fact="f-00000001", text="packages are installed with pnpm,  never npm")
        decision = self.admit(self.context(facts=[known]))
        self.assertEqual(decision.tier, "duplicate")
        self.assertIn("f-00000001", decision.hint)

    def test_at_most_ten_always_on_facts(self):
        facts = [dict(fact="f-%08d" % n, text="Fact %d." % n, always=True) for n in range(10)]
        self.assertIn("limit", self.admit(self.context(facts=facts), matchers=None, always=True).hint)
        self.assertEqual(self.admit(self.context(facts=facts)).tier, "active")


class Calls(GateCase):
    def test_a_call_is_tied_to_its_session(self):
        arguments = candidate()
        self.assertEqual(gate.call_key(arguments), gate.call_key(dict(reversed(list(arguments.items())))))
        gate.save_prompt(self.store_, "s2", "another session is open")
        self.assertEqual(gate.find_call(self.store_, arguments), (None, False))
        gate.note_call(self.store_, "s2", arguments, None)
        self.assertEqual(gate.find_call(self.store_, arguments), ("s2", False))
        gate.note_call(self.store_, "s1", {"id": "f-1"}, "agent-7")
        self.assertEqual(gate.find_call(self.store_, {"id": "f-1"}), ("s1", True))

    def test_with_one_live_session_a_missing_note_is_no_problem(self):
        self.assertEqual(gate.find_call(self.store_, {"anything": 1}), ("s1", False))


class Nudge(helper.ProjectCase):
    def test_wording_that_may_state_a_rule(self):
        for text, expected in (
                ("we use pnpm, never npm", ("we use", True)),
                ("ok. From now on, tests go next to the code", ("from now on", True)),
                ("Remember that we deploy from main", ("remember", True)),
                ("which command would you run? do not run it", ("do not", False)),
                ("do we always squash commits?", ("always", False)),
                ("do you remember the port? we must keep it", ("must", True)),
                ("I think we should keep handlers small", ("we should", False)),
                ("read the README and tell me what this is", (None, False)),
                ("use port 3001 for now, never 3000", ("for now", False)),
                ("we always squash until the release", ("until", False)),
                ("", (None, False))):
            self.assertEqual(gate.nudge_word(text), expected, text)


if __name__ == "__main__":
    import unittest
    unittest.main()
