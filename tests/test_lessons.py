"""M5: lessons from failures. What the hooks record, the nudge, and a lesson that cites evidence."""
import helper
from facts import gate, lessons
from test_capture import FormCase

NPM = {"command": "npm test"}
MAKE = {"command": "make test"}
LESSON = {"kind": "lesson", "text": "Tests are run with `make test`; `npm test` fails here."}


class CheckOf(helper.ProjectCase):
    def test_the_check_is_what_the_command_does_not_the_program(self):
        self.assertEqual(lessons.check_of("npm test"), ("test", "npm test", "npm test"))
        self.assertEqual(lessons.check_of("make test VERBOSE=1")[:2], ("test", "make test"))
        self.assertEqual(lessons.check_of("cd web && CI=1 npm run test:unit -- --watch")[:2], ("test", "npm run test:unit"))
        self.assertEqual(lessons.check_of("npx jest src/")[:2], ("test", "jest"))
        self.assertEqual(lessons.check_of("python3 -m pytest -x")[:2], ("test", "python3 -m pytest"))
        self.assertEqual(lessons.check_of("./check")[:2], ("check", "check"))
        self.assertEqual(lessons.check_of("cargo build --release")[:2], ("build", "cargo build"))
        self.assertEqual(lessons.check_of("docker compose up -d")[:2], ("docker compose up", "docker compose up"))

    def test_look_only_commands_and_plain_programs_are_not_checks(self):
        for command in ("ls tests", "cat tests/test_a.py", "grep -r test .", "git status", "git push",
                        "mkdir out", "python3 script.py", "", None):
            self.assertIsNone(lessons.check_of(command), command)

    def test_redirections_are_left_out(self):
        self.assertEqual(lessons.check_of("npm test 2>&1"), ("test", "npm test", "npm test"))

    def test_a_pass_counts_only_when_the_exit_code_is_the_checks(self):
        self.assertIsNotNone(lessons.check_of("cd web && make test", passed=True))
        for command in ("make test | tail -5", "make test || true", "make test; echo done", "make test &"):
            self.assertIsNone(lessons.check_of(command, passed=True), command)


class Observe(helper.ProjectCase):
    def setUp(self):
        helper.ProjectCase.setUp(self)
        self.store_ = self.store()

    def see(self, tool_input, failed=False, tool="Bash", **fields):
        payload = dict({"tool_name": tool, "tool_input": tool_input}, **fields)
        return lessons.observe(self.store_, "s1", payload, failed)

    def found(self):
        return list(lessons.found(self.store_, "s1").values())

    def test_another_command_for_the_same_check_is_strong_evidence(self):
        self.assertIsNone(self.see(NPM, failed=True))
        self.assertIsNone(self.see({"command": "cat package.json"}))
        nudge = self.see(MAKE)
        item, = self.found()
        self.assertEqual((item["check"], item["failed"], item["passed"], item["strong"]),
                         ("test", "npm test", "make test", True))
        self.assertIn(item["key"], nudge)
        self.assertIn("saved at once", nudge)

    def test_an_edit_in_between_makes_it_weak(self):
        self.see(NPM, failed=True)
        self.see({"file_path": "a.py"}, tool="Edit")
        nudge = self.see(MAKE)
        self.assertFalse(self.found()[0]["strong"])
        self.assertIn("asks the person", nudge)
        self.assertIn("ordinary bug", nudge)

    def test_a_setup_command_in_between_is_strong(self):
        self.see(NPM, failed=True)
        self.see({"command": "npm install"})
        self.assertIn("saved at once", self.see(NPM))

    def test_the_same_command_again_with_nothing_in_between_is_a_flake(self):
        self.see(NPM, failed=True)
        self.assertIsNone(self.see(NPM))
        self.assertEqual(self.found(), [])

    def test_other_checks_interrupts_and_background_runs_do_not_count(self):
        self.see(NPM, failed=True)
        self.assertIsNone(self.see({"command": "make build"}))
        self.assertIsNone(self.see({"command": "make test", "run_in_background": True}))
        self.assertEqual(self.found(), [])
        self.see({"command": "npm run lint"}, failed=True, is_interrupt=True)
        self.assertIsNone(self.see({"command": "make lint"}))

    def test_a_hidden_exit_code_is_read_from_the_output(self):
        # Seen in a live run: `npm test 2>&1 | tail`, then `make test 2>&1; echo "exit: $?"`.
        self.see({"command": "npm test 2>&1 | tail -n 100"},
                 tool_response={"stdout": 'npm error Missing script: "test"', "stderr": ""})
        nudge = self.see({"command": 'make test 2>&1; echo "exit: $?"'},
                         tool_response={"stdout": "3 tests passed\nexit: 0"})
        item, = self.found()
        self.assertEqual((item["failed"], item["passed"], item["strong"]), ("npm test", "make test", True))
        self.assertIn("saved at once", nudge)
        self.assertNotIn("Missing script", self.read(".facts", "local", "session", "s1", "checks.json"))

    def test_both_commands_in_one_line_are_weak_evidence(self):
        # Seen in the owner's dry run of the demo: Claude tried the command and its replacement in one call.
        nudge = self.see({"command": 'npm run build 2>&1 | tail -5; echo "---"; npm run build:css 2>&1 | tail -3'},
                         tool_response={"stdout": 'npm error Missing script: "build"\nnpm error To see a list of '
                                                  'scripts, run:\n---\n≈ tailwindcss v4.3.5\n\nDone in 30ms'})
        item, = self.found()
        self.assertEqual((item["check"], item["failed"], item["passed"], item["strong"]),
                         ("build", "npm run build", "npm run build:css", False))
        self.assertIn("asks the person", nudge)
        self.assertNotIn("Missing script", self.read(".facts", "local", "session", "s1", "checks.json"))

    def test_one_line_without_pipes_is_read_the_same_way(self):
        nudge = self.see({"command": "npm run build; npm run build:css"},
                         tool_response={"stdout": 'npm error Missing script: "build"\nDone in 30ms'})
        self.assertFalse(self.found()[0]["strong"])
        self.assertIn("asks the person", nudge)

    def test_one_line_is_no_pair_without_a_pass_after_the_last_failure(self):
        line = {"command": "npm run build 2>&1 | tail -5; npm run build:css 2>&1 | tail -3"}
        # nothing after the failure says that the second one passed
        self.assertIsNone(self.see(line, tool_response={"stdout": 'Done in 3ms\nnpm error Missing script: "build"'}))
        self.assertEqual(self.found(), [])
        # the failure is booked for the command that was tried first, so the other one can still pass later
        nudge = self.see({"command": "npm run build:css"})
        item, = self.found()
        self.assertEqual((item["failed"], item["passed"], item["strong"]),
                         ("npm run build", "npm run build:css", True))
        self.assertIn("saved at once", nudge)

    def test_two_different_checks_or_the_same_command_twice_are_no_pair(self):
        self.assertIsNone(self.see({"command": "npm test | tail; npm run lint | tail"},
                                   tool_response={"stdout": "1 failed\nlint ok"}))
        self.assertIsNone(self.see({"command": "make build | tail; make build | tail"},
                                   tool_response={"stdout": "make: *** [build] Error 1\ndone"}))
        self.assertEqual(self.found(), [])

    def test_a_hidden_pass_without_a_sign_of_it_is_weak(self):
        self.see(NPM, failed=True)
        self.assertIn("asks the person", self.see({"command": "make test | tail -3"},
                                                  tool_response={"stdout": "ran the suite"}))
        self.see({"command": "npm run lint"}, failed=True)
        self.assertIsNone(self.see({"command": "make lint | tail -3"}, tool_response={"stdout": ""}))
        self.assertIsNone(self.see({"command": "make lint | tail"}, tool_response={"stdout": "2 errors"}))
        self.assertEqual(len(self.found()), 1)

    def test_the_window_closes(self):
        self.see(NPM, failed=True)
        for _ in range(lessons.WINDOW):
            self.see({"command": "ls"})
        self.assertIsNone(self.see(MAKE))

    def test_one_nudge_per_pair_and_three_per_session(self):
        self.see(NPM, failed=True)
        self.assertTrue(self.see(MAKE))
        self.see(NPM, failed=True)
        self.assertIsNone(self.see(MAKE))
        self.assertEqual(len(self.found()), 1)
        for name in ("lint", "build", "format"):
            self.see({"command": "npm run %s" % name}, failed=True)
            nudge = self.see({"command": "make %s" % name})
            self.assertEqual(bool(nudge), name != "format")
        self.assertEqual(len(self.found()), 4)

    def test_no_nudge_when_the_lesson_is_known(self):
        self.store_.append("fact.added", fact="f-00000001", source="evidence",
                           **helper.fact(kind="lesson", matchers={"commands": ["make test"]}))
        self.see(NPM, failed=True)
        self.assertIsNone(self.see(MAKE))

    def test_a_command_with_a_secret_is_not_kept(self):
        self.see({"command": "ls"})
        self.see({"command": "npm test --token %s" % helper.FAKE_KEY}, failed=True)
        self.assertNotIn(helper.FAKE_KEY, self.read(".facts", "local", "session", "s1", "checks.json"))
        self.assertIsNone(self.see(MAKE))


class Admit(helper.ProjectCase):
    def setUp(self):
        helper.ProjectCase.setUp(self)
        self.store_ = self.store()
        self.strong = {"key": "v-00000001", "check": "test", "task": True, "failed": "npm test",
                       "passed": "make test", "prefixes": ["npm test", "make test"], "strong": True}
        self.weak = dict(self.strong, key="v-00000002", strong=False)

    def admit(self, agent=False, **changes):
        context = {"typed": [], "facts": [], "files": [], "agent": agent,
                   "evidence": {"v-00000001": self.strong, "v-00000002": self.weak}}
        return gate.admit(dict(LESSON, **changes), context)

    def test_strong_evidence_makes_the_lesson_active_with_matchers_from_the_evidence(self):
        decision = self.admit(evidence=["v-00000001"])
        self.assertEqual((decision.tier, decision.source), ("active", "evidence"))
        self.assertEqual(decision.fact["matchers"], {"commands": ["npm test", "make test"], "keywords": ["test"]})
        self.assertNotIn("quote", decision.fact)
        self.assertEqual(decision.cited, [self.strong])

    def test_claudes_matchers_are_kept_beside_them(self):
        decision = self.admit(evidence=["v-00000001"], matchers={"keywords": ["suite"], "commands": ["make test"]})
        self.assertEqual(decision.fact["matchers"],
                         {"commands": ["make test", "npm test"], "keywords": ["suite", "test"]})

    def test_weak_evidence_and_no_evidence_ask_the_person(self):
        self.assertEqual((self.admit(evidence=["v-00000002"]).tier, self.admit(evidence=["v-00000002"]).source),
                         ("ask", "evidence"))
        self.assertEqual(self.admit(evidence=["v-00000001", "v-00000002"]).tier, "ask")
        decision = self.admit(matchers={"commands": ["make test"]})
        self.assertEqual((decision.tier, decision.source), ("ask", "inferred"))

    def test_made_up_evidence_is_refused(self):
        self.assertIn("No evidence v-12345678", self.admit(evidence=["v-12345678"]).hint)
        self.assertIn("must be a list", self.admit(evidence="v-00000001").hint)

    def test_the_lesson_must_name_the_command_that_works(self):
        decision = self.admit(evidence=["v-00000001"], text="The test suite needs a build step first.")
        self.assertIn("Name the command that works", decision.hint)

    def test_only_a_lesson_goes_without_a_quote(self):
        self.assertIn("quote is missing", self.admit(kind="rule", matchers={"commands": ["make"]}).hint)
        self.assertIn("lesson only", self.admit(kind="rule", evidence=["v-00000001"]).hint)

    def test_a_subagents_lesson_waits(self):
        self.assertEqual(self.admit(agent=True, evidence=["v-00000001"]).tier, "pending")


class Session(FormCase):
    def post(self, tool_input, failed=False, tool="Bash", session="A", **fields):
        event = "PostToolUseFailure" if failed else "PostToolUse"
        if failed:
            fields.setdefault("error", "Exit code 1\nnpm ERR! Missing script: test " + helper.FAKE_KEY)
        return self.context(self.hook(event, session, tool_name=tool, tool_input=tool_input, **fields))

    def key(self):
        self.say("run the tests")
        self.assertEqual(self.post(NPM, failed=True), "")
        nudge = self.post(MAKE)
        self.assertIn("`npm test` failed", nudge)
        return nudge.split('["')[1].split('"]')[0]

    def test_fail_then_pass_gives_a_lesson_that_comes_back_in_the_next_session(self):
        self.start()
        key = self.key()
        text, failed = self.call("remember", dict(LESSON, evidence=[key]))
        self.assertFalse(failed, text)
        self.assertIn('Learned: "Tests are run with `make test`; `npm test` fails here." (lesson, when running '
                      '`npm test`, `make test`)', text)
        evidence, fact = self.log()
        self.assertEqual((evidence["type"], evidence["check"], evidence["failed"], evidence["passed"],
                          evidence["source"]), ("lesson.evidence", "test", "npm test", "make test", "system"))
        self.assertEqual((fact["source"], fact["evidence"], fact["tier"]), ("evidence", [evidence["id"]], "active"))
        self.assertNotIn("quote", fact)
        # Nothing of the error output is kept anywhere.
        self.assertNotIn("Missing script", self.read(".facts", "local", "session", "A", "checks.json"))
        self.hook("SessionEnd")
        self.hook("SessionStart", "B", source="startup")
        self.assertIn("Tests are run with `make test`", self.say("please run the tests", session="B"))

    def test_the_lesson_comes_up_with_the_command_when_it_was_not_shown_yet(self):
        self.start()
        self.call("remember", dict(LESSON, evidence=[self.key()]))
        self.hook("SessionStart", "B", source="startup")
        self.assertIn("make test", self.tool("Bash", NPM, session="B"))

    def test_calling_twice_writes_the_evidence_once(self):
        self.start()
        key = self.key()
        text, failed = self.call("remember", dict(LESSON, evidence=[key], text="Use the makefile for tests."))
        self.assertTrue(failed)
        self.call("remember", dict(LESSON, evidence=[key]))
        text, failed = self.call("remember", dict(LESSON, evidence=[key]))
        self.assertIn("Already known", text)
        self.assertEqual([event["type"] for event in self.log()], ["lesson.evidence", "fact.added"])

    def test_weak_evidence_opens_the_form(self):
        self.start()
        self.say("run the tests")
        self.post(NPM, failed=True)
        self.post({"file_path": self.path("api", "users.ts")}, tool="Edit")
        key = self.post(MAKE).split('["')[1].split('"]')[0]
        text, failed, forms = self.ask("remember", dict(LESSON, evidence=[key]),
                                       [{"result": {"action": "accept", "content": {"text": LESSON["text"]}}}])
        self.assertFalse(failed, text)
        self.assertIn("Claude proposes this lesson", forms[0]["message"])
        self.assertIn("`npm test` failed, then `make test` passed", forms[0]["message"])
        self.assertEqual([event["type"] for event in self.log()], ["lesson.evidence", "fact.added", "fact.confirmed"])

    def test_a_lesson_without_evidence_left_for_later_waits_for_review(self):
        self.start()
        self.say("run the tests")
        text, failed, forms = self.ask("remember", dict(LESSON, matchers={"commands": ["make test"]}),
                                       [{"result": {"action": "cancel"}}])
        self.assertIn("Kept for later", text)
        self.assertEqual(self.pending()[0]["source"], "inferred")
        text, failed, forms = self.ask("review", {}, [{"result": {"action": "accept", "content": {}}}])
        self.assertIn("Learned:", text)
        self.assertEqual(self.log()[0]["source"], "inferred")

    def test_nothing_is_taken_from_a_subagent(self):
        self.say("run the tests")
        self.post(NPM, failed=True, agent_id="agent-1")
        self.assertEqual(self.post(MAKE), "")
