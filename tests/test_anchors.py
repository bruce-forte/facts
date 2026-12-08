"""M7: anchors. What a fact points at, the rename that is followed, the flag when it is gone, and the form."""
import os
import shutil
import unittest

import helper
from facts import anchors
from test_capture import FormCase
from test_hooks import API

API_FACT = {"kind": "rule", "text": "Handlers in api/ return Result and never throw.", "quote": API,
            "reason": "The client retries on 500.", "matchers": {"paths": ["api/"]}}
DEV = "we always start the dev server with make dev"
DEV_FACT = {"kind": "rule", "text": "The dev server is started with make dev.", "quote": DEV,
            "matchers": {"commands": ["make dev"], "keywords": ["server"]},
            "anchors": [{"path": "Makefile", "symbol": "dev"}]}
LEGACY = "never touch api/legacy.ts by hand, it is generated"
LEGACY_FACT = {"kind": "rule", "text": "api/legacy.ts is generated and never edited by hand.", "quote": LEGACY,
               "matchers": {"paths": ["api/legacy.ts"]}}


class GitCase(helper.ProjectCase):
    git = True

    def setUp(self):
        helper.ProjectCase.setUp(self)
        os.mkdir(self.path("api"))
        self.put(os.path.join("api", "users.ts"), "export function listUsers() {}\n")
        self.put(os.path.join("api", "orders.ts"), "export function listOrders() {}\n")
        self.put("Makefile", "dev:\n\tnpm run dev\n\ndevelop-docs:\n\ttrue\n")
        self.commit("base")

    def commit(self, message):
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", message)

    def make(self, given=None, paths=None):
        return anchors.make(given, paths, self.store())

    def add(self, identity="f-00000001", **fields):
        return self.store().append("fact.added", fact=identity, session="A", source="user-quote",
                                   **helper.fact(**fields))

    def fact(self, identity="f-00000001"):
        return self.store().facts()[identity]

    def types(self):
        return [event["type"] for event in self.store().events()]


class Make(GitCase):
    def test_plain_paths_become_anchors_and_globs_do_not(self):
        found, hint = self.make(None, ["api/", "api/*.ts", "*.ts", "Makefile", "gone/"])
        self.assertIsNone(hint)
        self.assertEqual([anchor["path"] for anchor in found], ["api", "Makefile"])
        head = self.run_git("rev-parse", "HEAD").strip()
        self.assertEqual([anchor["commit"] for anchor in found], [head, head])
        self.assertRegex(found[1]["hash"], "^[0-9a-f]{16}$")

    def test_what_claude_names_is_checked(self):
        found, hint = self.make([{"path": "./Makefile", "symbol": "dev"}], ["api/"])
        self.assertIsNone(hint)
        self.assertEqual([(anchor["path"], anchor.get("symbol")) for anchor in found],
                         [("Makefile", "dev"), ("api", None)])
        self.assertIn("is not in the project now", self.make([{"path": "nope.ts"}])[1])
        self.assertIn("relative", self.make([{"path": "../x"}])[1])
        self.assertIn("relative", self.make([{"path": ".facts/events.jsonl"}])[1])
        self.assertIn("was not found", self.make([{"path": "Makefile", "symbol": "deploy"}])[1])
        self.assertIn("must be a file", self.make([{"path": "api", "symbol": "listUsers"}])[1])
        self.assertIn("must be a list", self.make("Makefile")[1])
        self.assertIn("needs `path`", self.make([{"symbol": "dev"}])[1])

    def test_a_symbol_is_a_whole_word(self):
        store = self.store()
        self.assertTrue(anchors.has_symbol(store, "Makefile", "dev"))
        self.assertFalse(anchors.has_symbol(store, "Makefile", "devel"))
        self.assertTrue(anchors.has_symbol(store, os.path.join("api", "users.ts"), "Users.listUsers"))
        self.assertFalse(anchors.has_symbol(store, os.path.join("api", "users.ts"), "list"))

    def test_outside_git_there_is_no_commit(self):
        shutil.rmtree(self.path(".git"))
        found, _ = self.make(None, ["api/"])
        self.assertEqual(sorted(found[0]), ["hash", "path"])

    def test_the_same_path_is_anchored_once(self):
        found, _ = self.make([{"path": "api/"}, {"path": "api"}], ["api/"])
        self.assertEqual(len(found), 1)


class Sweep(GitCase):
    def anchored(self, given=None, paths=None, **fields):
        found, hint = self.make(given, paths)
        self.assertIsNone(hint)
        matchers = {"paths": paths} if paths else {"commands": ["make dev"]}
        self.add(anchors=found, matchers=matchers, **fields)

    def sweep(self):
        return anchors.sweep(self.store(), "B")

    def test_nothing_happens_while_the_code_is_there(self):
        self.anchored(paths=["api/"])
        self.put(os.path.join("api", "users.ts"), "changed\n")
        self.assertEqual(self.sweep(), ([], [], []))
        self.assertEqual(self.types(), ["fact.added"])

    def test_a_folder_moved_with_git_mv_is_followed_before_and_after_the_commit(self):
        self.anchored(paths=["api/", "api/*.ts"])
        os.mkdir(self.path("server"))
        self.run_git("mv", "api", "server/api")
        moved, stale, _ = self.sweep()
        self.assertEqual([(old, new) for _, old, new in moved], [("api", "server/api")])
        self.assertEqual(stale, [])
        fact = self.fact()
        self.assertEqual(fact["matchers"]["paths"], ["server/api/", "server/api/*.ts"])
        self.assertEqual(fact["anchors"][0]["path"], "server/api")
        self.assertFalse(fact["stale"])
        event = self.store().events()[-1]
        self.assertEqual((event["type"], event["from"], event["to"], event["source"]),
                         ("fact.anchor_moved", "api", "server/api", "system"))
        self.assertIn("In `server/api/`", self.read(".facts", "FACTS.md"))
        self.commit("move")
        self.assertEqual(self.sweep(), ([], [], []))
        # Moved again: the diff still starts at the commit the anchor was made at.
        self.run_git("mv", "server/api", "http")
        self.commit("move again")
        moved, stale, _ = self.sweep()
        self.assertEqual([(old, new) for _, old, new in moved], [("server/api", "http")])
        self.assertEqual(self.fact()["matchers"]["paths"], ["http/", "http/*.ts"])

    def test_a_renamed_file_is_followed_with_its_symbol(self):
        self.anchored([{"path": "Makefile", "symbol": "dev"}])
        self.run_git("mv", "Makefile", "GNUmakefile")
        moved, stale, _ = self.sweep()
        self.assertEqual([(old, new) for _, old, new in moved], [("Makefile", "GNUmakefile")])
        self.assertEqual(stale, [])

    def test_a_deleted_file_flags_the_fact_once(self):
        self.anchored(paths=["api/users.ts"])
        os.remove(self.path("api", "users.ts"))
        moved, stale, _ = self.sweep()
        self.assertEqual(moved, [])
        self.assertEqual([reason for _, reason in stale], ["api/users.ts is gone"])
        self.assertTrue(self.fact()["stale"])
        self.assertEqual(len(self.sweep()[1]), 1)
        self.assertEqual(self.types(), ["fact.added", "fact.stale"])
        self.assertIn("may be out of date: api/users.ts is gone", self.read(".facts", "FACTS.md"))

    def test_a_folder_that_was_split_is_not_followed(self):
        self.anchored(paths=["api/"])
        os.mkdir(self.path("one"))
        os.mkdir(self.path("two"))
        self.run_git("mv", "api/users.ts", "one/users.ts")
        self.run_git("mv", "api/orders.ts", "two/orders.ts")
        moved, stale, _ = self.sweep()
        self.assertEqual(moved, [])
        self.assertEqual([reason for _, reason in stale], ["api is gone"])

    def test_a_plain_move_that_git_does_not_know_is_not_followed(self):
        self.anchored(paths=["api/"])
        os.rename(self.path("api"), self.path("handlers"))
        self.assertEqual([reason for _, reason in self.sweep()[1]], ["api is gone"])

    def test_a_symbol_that_is_gone_flags_and_coming_back_clears(self):
        self.anchored([{"path": "Makefile", "symbol": "dev"}])
        self.put("Makefile", "develop-docs:\n\ttrue\n")
        self.assertEqual([reason for _, reason in self.sweep()[1]], ["`dev` is no longer in Makefile"])
        self.put("Makefile", "dev:\n\ttrue\n")
        moved, stale, restored = self.sweep()
        self.assertEqual((moved, stale, len(restored)), ([], [], 1))
        self.assertFalse(self.fact()["stale"])
        self.assertEqual(self.types(), ["fact.added", "fact.stale", "fact.unstale"])

    def test_outside_git_a_missing_path_is_flagged(self):
        shutil.rmtree(self.path(".git"))
        self.anchored(paths=["api/"])
        shutil.rmtree(self.path("api"))
        self.assertEqual(len(self.sweep()[1]), 1)

    def test_a_fact_that_ended_is_not_judged(self):
        self.anchored(paths=["api/users.ts"])
        self.store().append("fact.retired", fact="f-00000001", reason="over")
        os.remove(self.path("api", "users.ts"))
        self.assertEqual(self.sweep(), ([], [], []))

    def test_look_adds_a_soft_note_for_changed_content_only(self):
        self.anchored(paths=["api/users.ts"])
        store = self.store()
        shown, moved = anchors.look(store, "B", store.current())
        self.assertNotIn("changed", shown[0])
        self.put(os.path.join("api", "users.ts"), "export function all() {}\n")
        store = self.store()
        shown, moved = anchors.look(store, "B", store.current())
        self.assertEqual((shown[0]["changed"], moved), (["api/users.ts"], []))
        self.assertEqual(self.types(), ["fact.added"])
        os.remove(self.path("api", "users.ts"))
        store = self.store()
        shown, _ = anchors.look(store, "B", store.current())
        self.assertTrue(shown[0]["stale"])
        self.assertNotIn("changed", shown[0])


class Sessions(FormCase):
    def setUp(self):
        FormCase.setUp(self)
        self.put(os.path.join("api", "legacy.ts"), "// generated\n")
        self.put("Makefile", "dev:\n\ttrue\n")
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", "more")

    def start_session(self, session, source="startup"):
        answer = self.hook("SessionStart", session, source=source) or {}
        return self.context(answer), answer.get("systemMessage", "")

    def remember(self, said, fact):
        self.start()
        self.say(said)
        text, failed, _ = self.ask("remember", fact)
        self.assertFalse(failed, text)
        return self.log()[-1]

    def state(self, identity):
        return self.store().facts()[identity]

    def test_remember_anchors_the_named_folder_and_what_claude_adds(self):
        added = self.remember(API, API_FACT)
        self.assertEqual([anchor["path"] for anchor in added["anchors"]], ["api"])
        self.say(DEV)
        text, failed, _ = self.ask("remember", DEV_FACT)
        self.assertFalse(failed, text)
        self.assertEqual([(anchor["path"], anchor["symbol"]) for anchor in self.log()[-1]["anchors"]],
                         [("Makefile", "dev")])
        text, failed, _ = self.ask("remember", dict(DEV_FACT, text="Dev runs through make dev.",
                                                    anchors=[{"path": "Makefile", "symbol": "serve"}]))
        self.assertTrue(failed)
        self.assertIn("was not found in Makefile", text)

    def test_the_rule_follows_the_folder(self):
        added = self.remember(API, API_FACT)
        os.mkdir(self.path("server"))
        self.run_git("mv", "api", "server/api")
        context, message = self.start_session("B")
        line = '"Handlers in api/ return Result and never throw." now points at server/api (api was renamed).'
        self.assertEqual(message, "facts plugin: %s" % line)
        self.assertIn("was renamed, and the facts were moved along", context)
        self.assertIn(line, context)
        self.assertEqual(self.log()[-1]["type"], "fact.anchor_moved")
        shown = self.tool("Edit", {"file_path": self.path("server", "api", "users.ts")}, "B")
        self.assertIn("Handlers in api/ return Result", shown)
        self.assertEqual(self.tool("Edit", {"file_path": self.path("web", "users.ts")}, "B"), "")
        self.assertEqual(self.start_session("C"), ("", ""))
        self.assertEqual(self.state(added["fact"])["matchers"]["paths"], ["server/api/"])

    def test_a_rename_in_the_middle_of_a_session_is_seen_before_the_fact_is_shown(self):
        self.remember(API, API_FACT)
        self.start_session("B")
        self.run_git("mv", "api", "handlers")
        shown = self.say("please change api/users.ts", "B")
        self.assertIn("Handlers in api/ return Result", shown)
        self.assertIn("now points at handlers (api was renamed)", shown)

    def test_a_deleted_file_flags_the_fact_and_claude_is_told_to_open_the_form(self):
        added = self.remember(LEGACY, LEGACY_FACT)
        os.remove(self.path("api", "legacy.ts"))
        context, message = self.start_session("B")
        line = '"api/legacy.ts is generated and never edited by hand." may be out of date: api/legacy.ts is gone'
        self.assertIn(line, message)
        self.assertIn("answer the form or type /facts:review", message)
        self.assertIn("`review` tool with stale: true", context)
        self.assertIn(line, context)
        self.assertTrue(self.state(added["fact"])["stale"])
        # It is still brought up, with the warning.
        self.assertIn("may be out of date: api/legacy.ts is gone", self.say("regenerate api/legacy.ts please", "B"))
        # Asked once per day; the person still sees the line.
        context, message = self.start_session("C")
        self.assertNotIn("stale: true", context)
        self.assertIn(line, message)
        # A resumed conversation is not told again.
        self.assertEqual(self.start_session("C", "resume"), ("", ""))

    def stale_fact(self):
        added = self.remember(LEGACY, LEGACY_FACT)
        os.remove(self.path("api", "legacy.ts"))
        self.start_session("B")
        return added["fact"]

    def test_the_form_retire(self):
        identity = self.stale_fact()
        text, failed, forms = self.ask("review", {"stale": True}, [
            {"result": {"action": "accept", "content": {"text": LEGACY_FACT["text"], "what": "retire it"}}}], "B")
        self.assertFalse(failed, text)
        self.assertIn("This fact may be out of date: api/legacy.ts is gone.", forms[0]["message"])
        properties = forms[0]["requestedSchema"]["properties"]
        self.assertEqual(properties["what"]["enum"], ["update it", "retire it", "keep it as it is"])
        self.assertEqual(properties["text"]["default"], LEGACY_FACT["text"])
        self.assertIn('Ended: "api/legacy.ts is generated', text)
        self.assertEqual(self.state(identity)["status"], "retired")
        self.assertEqual(self.log()[-1]["source"], "user-quote")

    def test_the_form_keep_drops_the_dead_anchor_for_good(self):
        identity = self.stale_fact()
        text, failed, forms = self.ask("review", {"stale": True}, [
            {"result": {"action": "accept", "content": {"what": "keep it as it is"}}}], "B")
        self.assertIn("Kept:", text)
        state = self.state(identity)
        self.assertEqual((state["status"], state["stale"], state["anchors"]), ("active", False, []))
        self.assertEqual(self.log()[-1]["reason"], "kept by a person")
        self.assertEqual(self.start_session("C"), ("", ""))
        self.assertEqual(self.log()[-1]["type"], "fact.unstale")

    def test_the_form_update_takes_new_words_and_a_new_place(self):
        identity = self.stale_fact()
        self.put(os.path.join("web", "generated.ts"), "// generated\n")
        text, failed, forms = self.ask("review", {"stale": True}, [
            {"result": {"action": "accept", "content": {
                "text": "web/generated.ts is generated and never edited by hand.", "now_at": "web/generated.ts",
                "what": "update it"}}}], "B")
        self.assertIn('Updated: "web/generated.ts is generated and never edited by hand." now points at '
                      "web/generated.ts", text)
        state = self.state(identity)
        self.assertEqual((state["text"], state["stale"], state["matchers"]["paths"]),
                         ("web/generated.ts is generated and never edited by hand.", False, ["web/generated.ts"]))
        self.assertEqual([anchor["path"] for anchor in state["anchors"]], ["web/generated.ts"])
        self.assertEqual([event["type"] for event in self.log()[-3:]],
                         ["fact.confirmed", "fact.anchor_moved", "fact.unstale"])
        self.assertIn("web/generated.ts is generated", self.tool(
            "Edit", {"file_path": self.path("web", "generated.ts")}, "B"))

    def test_the_form_a_place_that_is_not_there_changes_nothing(self):
        identity = self.stale_fact()
        text, failed, forms = self.ask("review", {"stale": True}, [
            {"result": {"action": "accept", "content": {"now_at": "nowhere/x.ts", "what": "update it"}}}], "B")
        self.assertIn("Not changed: nowhere/x.ts is not in the project", text)
        self.assertTrue(self.state(identity)["stale"])

    def test_escape_and_decline_leave_it_flagged(self):
        identity = self.stale_fact()
        for answer in ({"action": "cancel"}, {"action": "decline"}):
            text, failed, forms = self.ask("review", {"stale": True}, [{"result": answer}], "B")
            self.assertIn("stays marked as maybe out of date", text)
            self.assertIn("1 fact may still be out of date", text)
        self.assertTrue(self.state(identity)["stale"])

    def test_review_finds_the_file_restored_and_asks_nothing(self):
        identity = self.stale_fact()
        self.put(os.path.join("api", "legacy.ts"), "// generated\n")
        text, failed, forms = self.ask("review", {"stale": True}, [], "B")
        self.assertEqual(forms, [])
        self.assertIn("No fact is out of date any more.", text)
        self.assertFalse(self.state(identity)["stale"])

    def test_review_walks_stale_facts_first_and_then_the_remarks(self):
        self.stale_fact()
        self.say("i think we should keep handlers small", "B")
        self.ask("remember", {"kind": "rule", "text": "Handlers are kept small.",
                              "quote": "i think we should keep handlers small",
                              "matchers": {"keywords": ["handler"]}}, [{"result": {"action": "cancel"}}], "B")
        text, failed, forms = self.ask("review", {}, [
            {"result": {"action": "accept", "content": {"what": "keep it as it is"}}},
            {"result": {"action": "decline"}}], "B")
        self.assertEqual(len(forms), 2)
        self.assertIn("This fact may be out of date", forms[0]["message"])
        self.assertIn("Remember this for the project?", forms[1]["message"])
        self.assertIn("Kept:", text)
        self.assertIn("Declined:", text)
        text, failed, forms = self.ask("review", {"stale": True}, [], "B")
        self.assertIn("No fact is marked as out of date.", text)

    def test_without_a_form_the_stale_facts_are_listed(self):
        added = self.remember(LEGACY, LEGACY_FACT)
        os.remove(self.path("api", "legacy.ts"))
        self.start_session("B")
        self.server.stdin.close()
        self.server.wait(timeout=10)
        self.server.stdout.close()
        self.server = None
        self.start(elicitation=False)
        text, failed, forms = self.ask("review", {"stale": True}, [], "B")
        self.assertIn("may be out of date: api/legacy.ts is gone", text)
        self.assertTrue(self.state(added["fact"])["stale"])

    def test_changed_content_is_a_soft_note_when_the_fact_is_shown(self):
        self.remember(LEGACY, LEGACY_FACT)
        self.put(os.path.join("api", "legacy.ts"), "// generated again\n")
        context, message = self.start_session("B")
        self.assertEqual((context, message), ("", ""))
        shown = self.tool("Edit", {"file_path": self.path("api", "legacy.ts")}, "B")
        self.assertIn("`api/legacy.ts` changed since this was recorded", shown)
        self.assertNotIn("changed since", self.read(".facts", "FACTS.md"))


if __name__ == "__main__":
    unittest.main()
