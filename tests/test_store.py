import json
import os
import unittest

import helper
from facts import secrets, store
from facts.store import InvalidEvent


def lines(text):
    return [json.loads(line) for line in text.splitlines()]


class FirstWrite(helper.ProjectCase):
    git = True

    def test_nothing_exists_before_the_first_write(self):
        self.store().events()
        self.store().current()
        self.assertFalse(os.path.exists(self.path(".facts")))

    def test_first_write_sets_up_the_folder(self):
        self.store().append("fact.added", fact="f-0a1b2c3d", session="s1", source="user-quote", **helper.fact())
        self.assertEqual(sorted(os.listdir(self.path(".facts"))),
                         [".gitattributes", ".gitignore", "FACTS.md", "events.jsonl"])
        self.assertIn("events.jsonl merge=union", self.read(".facts", ".gitattributes"))
        self.assertEqual(self.read(".facts", ".gitignore"), "local/\n")

    def test_local_folder_is_ignored_by_git(self):
        self.store().append("fact.added", fact="f-0a1b2c3d", source="user-quote", **helper.fact())
        self.store().write_local("note.txt", "x\n")
        self.assertEqual(self.run_git("status", "--porcelain", "--untracked-files=all").split(),
                         ["??", ".facts/.gitattributes", "??", ".facts/.gitignore", "??", ".facts/FACTS.md",
                          "??", ".facts/events.jsonl"])

    def test_with_only_local_data_git_sees_nothing(self):
        self.store().write_local("note.txt", "x\n")
        self.assertEqual(self.run_git("status", "--porcelain", "--untracked-files=all"), "")
        self.assertEqual(sorted(os.listdir(self.path(".facts"))), [".gitignore", "local"])
        # The first fact makes the folder a shared one.
        self.store().append("fact.added", fact="f-0a1b2c3d", source="user-quote", **helper.fact())
        self.assertEqual(self.read(".facts", ".gitignore"), "local/\n")
        self.assertIn(".facts/events.jsonl", self.run_git("status", "--porcelain", "--untracked-files=all"))

    def test_unused_folder_is_removed_and_a_used_one_is_kept(self):
        store = self.store()
        store.write_local(store.session_file("s1", "prompts.jsonl"), "{}\n")
        self.assertFalse(store.remove_if_unused())
        store.end_session("s1")
        self.assertTrue(store.remove_if_unused())
        self.assertFalse(os.path.exists(self.path(".facts")))
        store.append("fact.added", fact="f-0a1b2c3d", source="user-quote", **helper.fact())
        self.assertFalse(store.remove_if_unused())
        self.assertTrue(os.path.exists(self.path(".facts", "events.jsonl")))

    def test_files_lists_the_project(self):
        os.mkdir(self.path("api"))
        self.put(os.path.join("api", "users.ts"), "x\n")
        self.assertEqual(self.store().files(), ["api/users.ts"])

    def test_two_branches_adding_facts_merge_without_conflict(self):
        self.store().append("fact.added", fact="f-00000001", source="user-quote", **helper.fact())
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", "base")
        self.run_git("checkout", "-qb", "other")
        self.store().append("fact.added", fact="f-00000002", source="user-quote",
                            **helper.fact(text="Handlers return Result.", matchers={"paths": ["api/**"]}))
        self.run_git("commit", "-qam", "other")
        self.run_git("checkout", "-q", "main")
        self.store().append("fact.added", fact="f-00000003", source="user-quote",
                            **helper.fact(text="Tests run with make test.", matchers={"commands": ["make"]}))
        self.run_git("commit", "-qam", "main")
        self.run_git("merge", "-q", "other", "-m", "merge")
        self.assertEqual(sorted(self.store().facts()), ["f-00000001", "f-00000002", "f-00000003"])
        self.assertTrue(self.store().write_facts_md() in (True, False))
        self.assertEqual(self.read(".facts", "FACTS.md").count("\n- "), 3)


class Append(helper.ProjectCase):
    git = True

    def test_envelope_is_set_by_the_store(self):
        event = self.store().append("fact.added", fact="f-0a1b2c3d", session="s1", source="user-quote",
                                    **helper.fact())
        self.assertEqual(lines(self.read(".facts", "events.jsonl")), [event])
        self.assertEqual((event["v"], event["author"], event["branch"], event["session"]),
                         (1, "Test Person", "main", "s1"))
        self.assertRegex(event["id"], r"^e-[0-9a-f]{16}$")
        self.assertRegex(event["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_caller_cannot_set_the_envelope(self):
        for name in ("author", "ts", "branch", "id", "v"):
            with self.assertRaises(InvalidEvent):
                self.store().append("fact.retired", fact="f-0a1b2c3d", reason="x", **{name: "forged"})
        self.assertFalse(os.path.exists(self.path(".facts")))

    def test_invalid_event_writes_nothing(self):
        with self.assertRaises(InvalidEvent):
            self.store().append("fact.added", fact="f-0a1b2c3d", source="user-quote", **helper.fact(kind="guess"))
        with self.assertRaises(InvalidEvent):
            self.store().append("fact.sneezed", fact="f-0a1b2c3d")
        self.assertFalse(os.path.exists(self.path(".facts")))

    def test_event_ids_are_random(self):
        ids = {self.store().append("fact.retired", fact="f-0a1b2c3d", reason="x")["id"] for _ in range(20)}
        self.assertEqual(len(ids), 20)

    def test_author_is_never_an_email(self):
        self.run_git("config", "user.name", "person" + "@" + "example.org")
        author = self.store().append("fact.retired", fact="f-0a1b2c3d", reason="x")["author"]
        self.assertNotIn("@", author)

    def test_outside_git_branch_is_empty(self):
        import shutil
        shutil.rmtree(self.path(".git"))
        event = self.store().append("fact.retired", fact="f-0a1b2c3d", reason="x")
        self.assertEqual(event["branch"], "")
        self.assertTrue(event["author"])

    def test_broken_lines_in_the_log_are_skipped(self):
        self.store().append("fact.retired", fact="f-0a1b2c3d", reason="x")
        with open(self.path(".facts", "events.jsonl"), "a") as handle:
            handle.write("<<<<<<< HEAD\n\n[1, 2]\n")
        self.assertEqual(len(self.store().events()), 1)


class Secrets(helper.ProjectCase):
    def test_secret_in_a_fact_is_refused_and_nothing_is_written(self):
        for field in ("text", "quote", "reason"):
            with self.assertRaises(secrets.SecretRefused):
                self.store().append("fact.added", fact="f-0a1b2c3d", source="user-quote",
                                    **helper.fact(**{field: "use " + helper.FAKE_KEY}))
        with self.assertRaises(secrets.SecretRefused):
            self.store().append("fact.added", fact="f-0a1b2c3d", source="user-quote",
                                **helper.fact(matchers={"commands": ["curl " + helper.FAKE_URL]}))
        self.assertFalse(os.path.exists(self.path(".facts")))

    def test_env_file_value_is_refused(self):
        self.put(helper.ENV_FILE, "DEPLOY_TOKEN=tok-abc-12345\n")
        with self.assertRaises(secrets.SecretRefused):
            self.store().append("fact.added", fact="f-0a1b2c3d", source="user-quote",
                                **helper.fact(text="Deploy with tok-abc-12345."))

    def test_environment_value_is_refused(self):
        with self.assertRaises(secrets.SecretRefused):
            self.store({"DB_PASSWORD": "opensesame"}).write_local("note.txt", "log in with opensesame\n")
        self.assertFalse(os.path.exists(self.path(".facts", "local", "note.txt")))

    def test_every_write_is_checked(self):
        with self.assertRaises(secrets.SecretRefused):
            self.store().write_local("session/s1/prompts.jsonl", helper.FAKE_GITHUB + "\n", append=True)
        self.assertFalse(os.path.exists(self.path(".facts", "local")))

    def test_error_log_drops_a_message_that_holds_a_secret(self):
        self.store().log_error("Stop", ValueError("bad value " + helper.FAKE_KEY))
        text = self.read(".facts", "local", "errors.log")
        self.assertIn("Stop ValueError", text)
        self.assertNotIn(helper.FAKE_KEY, text)

    def test_writes_stay_inside_the_folder(self):
        with self.assertRaises(ValueError):
            self.store()._write("../CLAUDE.md", "x")
        with self.assertRaises(ValueError):
            self.store().write_local("../../CLAUDE.md", "x")
        self.assertEqual(os.listdir(self.project), [])

    def test_no_other_module_opens_a_file_for_writing(self):
        import re
        writing = re.compile(r"""open\([^)]*["'][wax+]b?["']|\.write_text\(|os\.open\(""")
        found = []
        for folder, _, names in os.walk(os.path.join(helper.PLUGIN, "facts")):
            for name in names:
                path = os.path.join(folder, name)
                if not name.endswith(".py") or path == store.__file__:
                    continue
                with open(path, encoding="utf-8") as handle:
                    if writing.search(handle.read()):
                        found.append(name)
        self.assertEqual(found, [])


class Fold(helper.ProjectCase):
    def add(self, fact_id, **changes):
        source = changes.pop("source", "user-quote")
        return self.store().append("fact.added", fact=fact_id, source=source, **helper.fact(**changes))

    def status(self, fact_id):
        return self.store().facts()[fact_id]["status"]

    def current(self):
        return sorted(state["fact"] for state in self.store().current())

    def test_added_fact_is_current(self):
        self.add("f-00000001")
        self.assertEqual(self.current(), ["f-00000001"])
        state = self.store().facts()["f-00000001"]
        self.assertEqual((state["text"], state["violations"], state["promoted"], state["stale"]),
                         ("We use pnpm, never npm.", 0, False, False))

    def test_pending_fact_is_not_current_until_confirmed(self):
        self.add("f-00000001", tier="pending", source="inferred")
        self.assertEqual(self.current(), [])
        self.store().append("fact.confirmed", fact="f-00000001", text="We use pnpm.", lifetime={"type": "session"})
        state = self.store().facts()["f-00000001"]
        self.assertEqual((state["status"], state["text"], state["lifetime"]),
                         ("active", "We use pnpm.", {"type": "session"}))

    def test_retired_and_expired_facts_are_not_current(self):
        self.add("f-00000001")
        self.add("f-00000002", text="Use port 3001.", lifetime={"type": "session"})
        self.store().append("fact.retired", fact="f-00000001", reason="asked to forget")
        self.store().append("fact.expired", fact="f-00000002", reason="the session ended")
        self.assertEqual(self.current(), [])
        self.assertEqual((self.status("f-00000001"), self.status("f-00000002")), ("retired", "expired"))
        self.assertEqual(len(self.store().events()), 4)  # history stays

    def test_replacement_ends_the_old_fact(self):
        self.add("f-00000001")
        self.add("f-00000002", text="We use bun.", supersedes="f-00000001")
        self.assertEqual(self.current(), ["f-00000002"])
        self.assertEqual(self.store().facts()["f-00000001"]["superseded_by"], "f-00000002")

    def test_pending_replacement_replaces_nothing(self):
        self.add("f-00000001")
        self.add("f-00000002", text="We use bun.", supersedes="f-00000001", tier="pending", source="inferred")
        self.assertEqual(self.current(), ["f-00000001"])
        self.store().append("fact.confirmed", fact="f-00000002")
        self.assertEqual(self.current(), ["f-00000002"])

    def test_retiring_a_replacement_brings_the_old_fact_back(self):
        self.add("f-00000001")
        self.add("f-00000002", text="We use bun.", supersedes="f-00000001")
        self.store().append("fact.retired", fact="f-00000002", reason="undo")
        self.assertEqual(self.current(), ["f-00000001"])

    def test_violations_promotion_and_staleness(self):
        self.add("f-00000001", anchors=[{"path": "api/a.py", "hash": "0a1b2c3d"}])
        for _ in range(2):
            self.store().append("fact.violated", fact="f-00000001", tool="Bash", matched="npm")
        self.store().append("fact.promoted", fact="f-00000001")
        self.store().append("fact.stale", fact="f-00000001", reason="api/a.py is gone")
        self.store().append("fact.anchor_moved", fact="f-00000001", **{"from": "api/a.py", "to": "http/a.py"})
        state = self.store().facts()["f-00000001"]
        self.assertEqual((state["violations"], state["promoted"], state["stale"], state["anchors"][0]["path"]),
                         (2, True, True, "http/a.py"))
        self.store().append("fact.unstale", fact="f-00000001", reason="restored")
        self.assertFalse(self.store().facts()["f-00000001"]["stale"])

    def test_order_of_lines_does_not_matter(self):
        events = [
            {"type": "fact.retired", "fact": "f-00000001", "ts": "2026-12-06T10:00:02Z", "reason": "x"},
            {"type": "fact.added", "fact": "f-00000001", "ts": "2026-12-06T10:00:01Z", "tier": "active"},
            {"type": "fact.retired", "fact": "f-99999999", "ts": "2026-12-06T10:00:03Z", "reason": "unknown fact"},
        ]
        self.assertEqual(store.fold(events)["f-00000001"]["status"], "retired")
        self.assertEqual(list(store.fold(events)), ["f-00000001"])


class FactsMd(helper.ProjectCase):
    def test_lists_current_facts_one_line_each_grouped_by_scope(self):
        s = self.store()
        s.append("fact.added", fact="f-00000001", source="user-quote", **helper.fact(always=True, matchers=None))
        s.append("fact.added", fact="f-00000002", source="user-quote",
                 **helper.fact(text="Handlers return Result,\nnever throw.", reason="The client retries on 500.",
                               matchers={"paths": ["api/**"]}))
        s.append("fact.added", fact="f-00000003", source="user-quote",
                 **helper.fact(text="Use port 3001.", lifetime={"type": "session"}, matchers={"keywords": ["port"]}))
        s.append("fact.added", fact="f-00000004", source="inferred", **helper.fact(text="Maybe.", tier="pending"))
        s.append("fact.retired", fact="f-00000003", reason="x")
        text = self.read(".facts", "FACTS.md")
        self.assertIn("Do not edit", text)
        self.assertLess(text.index("## Always"), text.index("## In `api/**`"))
        self.assertIn("- Handlers return Result, never throw. Why: The client retries on 500. (rule; ", text)
        self.assertIn("`f-00000002`", text)
        self.assertEqual(text.count("\n- "), 2)
        self.assertNotIn("Maybe.", text)
        self.assertNotIn("port 3001", text)

    def test_rewritten_only_when_it_changed(self):
        s = self.store()
        self.assertFalse(s.write_facts_md())  # no log yet: nothing is created
        self.assertFalse(os.path.exists(self.path(".facts")))
        s.append("fact.added", fact="f-00000001", source="user-quote", **helper.fact())
        self.assertFalse(s.write_facts_md())
        self.put(os.path.join(".facts", "FACTS.md"), "edited by hand\n")
        self.assertTrue(s.write_facts_md())
        self.assertIn("We use pnpm", self.read(".facts", "FACTS.md"))


class SessionData(helper.ProjectCase):
    def test_session_data_is_deleted_at_start_and_end(self):
        s = self.store()
        s.write_local(s.session_file("old", "prompts.jsonl"), "a\n")
        s.write_local(s.session_file("now", "prompts.jsonl"), "b\n")
        s.write_local("pending.jsonl", "kept\n")
        s.clear_sessions(keep="now")
        self.assertEqual(os.listdir(self.path(".facts", "local", "session")), ["now"])
        s.end_session("now")
        self.assertEqual(os.listdir(self.path(".facts", "local", "session")), [])
        self.assertEqual(s.read_local("pending.jsonl"), "kept\n")

    def test_session_name_cannot_leave_the_folder(self):
        s = self.store()
        s.write_local(s.session_file("../../../x", "f"), "a\n")
        self.assertEqual(os.listdir(self.project), [".facts"])

    def test_first_warning_is_true_once_per_session(self):
        s = self.store()
        self.assertEqual([s.first_warning("a"), s.first_warning("a"), s.first_warning("b")], [True, False, True])


if __name__ == "__main__":
    unittest.main()
