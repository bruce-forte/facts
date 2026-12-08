"""The log as it really arrives: merged, edited by hand, written by two hooks at once.

Random cases use a fixed seed, so a failure can be run again.
"""
import itertools
import json
import os
import random
import unittest

import helper
from facts import dispatcher, lessons, lifetime, render, secrets, store

FACT = "f-0000000a"
OTHER = "f-0000000b"
TYPES = ["fact.added", "fact.confirmed", "fact.retired", "fact.expired", "fact.violated", "fact.promoted",
         "fact.allowed_once", "fact.stale", "fact.unstale", "fact.anchor_moved", "lesson.evidence"]
STATUSES = ("active", "pending", "retired", "expired", "superseded")
JUNK = [None, 5, 1.5, True, "", "x", "--output=x", [], ["x"], [5], {}, {"x": 5}, {"path": 5}, [{"path": "a"}],
        [None], {"paths": 5}, {"type": 5}, {"type": "until-date", "value": 5}, {"type": "until-branch-merged",
                                                                                "value": "main", "at": "--x"}]
# Names a line may carry: the fields of every event, and the ones the fold works out for itself.
NAMES = ["v", "id", "type", "fact", "ts", "session", "author", "branch", "source", "kind", "text", "quote", "reason",
         "lifetime", "matchers", "always", "enforcement", "anchors", "evidence", "tier", "supersedes", "tool",
         "matched", "from", "to", "check", "failed", "passed", "status", "violations", "promoted", "stale",
         "stale_reason", "ended", "ended_reason", "last_violation", "promoted_by", "promoted_on", "superseded_by",
         "changed", "back"]
COUNTER = itertools.count(1)


def event(type_, second, fact_=FACT, **fields):
    made = {"v": 1, "id": "e-%016x" % next(COUNTER), "type": type_, "fact": fact_,
            "ts": "2026-12-08T10:00:%02dZ" % second, "session": "s", "author": "Test Person", "branch": "main",
            "source": "system"}
    if type_ == "fact.added":
        made.update(helper.fact())
    elif type_ in ("fact.retired", "fact.expired", "fact.stale", "fact.unstale"):
        made["reason"] = "x"
    elif type_ == "fact.violated":
        made.update(tool="Bash", matched="npm")
    elif type_ == "fact.anchor_moved":
        made.update({"from": "api", "to": "http"})
    made.update(fields)
    return made


def damaged(rng, made):
    """An event with up to three of its fields taken away or set to something they should not be."""
    for _ in range(rng.randint(0, 3)):
        name = rng.choice(NAMES)
        if rng.random() < 0.3:
            made.pop(name, None)
        else:
            made[name] = rng.choice(JUNK)
    return made


class Taken(unittest.TestCase):
    """What `store.taken` makes of one line."""

    def take(self, **changes):
        return store.taken(event("fact.added", 0, **changes))

    def test_a_line_as_the_store_writes_it_is_taken_as_it_is(self):
        made = event("fact.added", 0, anchors=[{"path": "api", "hash": "0a1b", "commit": "abc1234"}],
                     lifetime={"type": "until-branch-merged", "value": "redesign", "at": "abc1234", "new": True})
        self.assertEqual(store.taken(made), made)

    def test_null_stands_for_a_field_left_out(self):
        self.assertEqual(store.taken(event("fact.retired", 1, reason=None))["type"], "fact.retired")
        self.assertNotIn("reason", self.take(reason=None))

    def test_a_known_field_of_the_wrong_type_drops_the_line(self):
        for name in ("id", "type", "ts", "fact", "author", "kind", "text", "quote", "reason", "supersedes", "check"):
            for junk in (5, ["x"], {"x": 1}, True):
                self.assertIsNone(self.take(**{name: junk}), name)
        for changes in ({"always": "false"}, {"tier": "draft"}, {"matchers": ["npm"]}, {"anchors": {"path": "a"}},
                        {"evidence": [5]}, {"evidence": "e-1"}, {"lifetime": "permanent"}, {"lifetime": {"type": 5}},
                        {"lifetime": {"type": "ask", "value": 5}}, {"lifetime": {"type": "until-text-gone",
                                                                                 "value": "x", "path": 5}}):
            self.assertIsNone(self.take(**changes), changes)
        self.assertIsNone(store.taken([1, 2]))

    def test_what_an_event_cannot_do_without_drops_the_line(self):
        for name in ("type", "ts", "fact", "kind", "text", "author"):
            made = event("fact.added", 0)
            del made[name]
            self.assertIsNone(store.taken(made), name)
        for name in ("from", "to", "fact"):
            made = event("fact.anchor_moved", 0)
            del made[name]
            self.assertIsNone(store.taken(made), name)
        self.assertIsNotNone(store.taken(event("lesson.evidence", 0, fact=None)))

    def test_a_fact_id_the_store_could_not_write_drops_the_line(self):
        # No event could be written about it: it could never be ended.
        for identity in ("F-1", "f-1", "f-0000000g", "../x", "f-12345678\n"):
            self.assertIsNone(self.take(fact=identity), identity)

    def test_only_the_unusable_part_of_matchers_and_anchors_is_dropped(self):
        made = self.take(matchers={"commands": ["npm"], "regex": {"x": 1}, "paths": [5]},
                         anchors=[{"path": "api", "line": 12, "hash": "0a"}, {"symbol": "x"}, "api", {"path": ""},
                                  {"path": "/dev/zero"}, {"path": "../other"}, {"path": "-x"}])
        self.assertEqual((made["matchers"], made["anchors"]), ({"commands": ["npm"]}, [{"path": "api", "hash": "0a"}]))

    def test_nothing_from_a_line_reaches_git_as_an_option(self):
        made = self.take(anchors=[{"path": "api", "commit": "--output=x"}],
                         lifetime={"type": "until-branch-merged", "value": "main", "at": "--output=x"})
        self.assertEqual((made["anchors"], made["lifetime"]),
                         ([{"path": "api"}], {"type": "until-branch-merged", "value": "main"}))
        for value in ("--output=x", "-p", "HEAD", "abc123", "abc1234\n", "", None, 5):
            self.assertFalse(store.is_commit(value), value)
        self.assertTrue(store.is_commit("abc1234"))

    def test_a_field_this_version_does_not_know_is_let_through(self):
        self.assertEqual(self.take(confidence={"x": 1})["confidence"], {"x": 1})
        self.assertEqual(store.taken(event("fact.future", 0, more=[1]))["more"], [1])


class LogAsItArrives(helper.ProjectCase):
    git = True

    def add(self, fact_id=FACT, **changes):
        return self.store().append("fact.added", fact=fact_id, source="user-quote", **helper.fact(**changes))

    def more(self, *lines):
        os.makedirs(self.path(".facts"), exist_ok=True)
        with open(self.path(".facts", "events.jsonl"), "ab") as handle:
            for line in lines:
                handle.write((line if isinstance(line, bytes) else json.dumps(line).encode("utf-8")) + b"\n")

    def test_a_line_that_does_not_fit_is_skipped_counted_and_the_rest_holds(self):
        self.add()
        self.more(b'{"type": "fact.added"}', b"<<<<<<< HEAD", b"[" * 200000, b'{"type": "fact.add\xc3',
                  event("fact.retired", 1, reason=["x"]), event("fact.added", 2, "F-1"))
        s = self.store()
        self.assertEqual([state["fact"] for state in s.current()], [FACT])
        self.assertEqual(s.skipped, 6)
        self.assertIsNone(dispatcher.handle("SessionStart", {"session_id": "s1"}, s))
        self.assertIn("events.jsonl UnreadableLines: 6 lines", s.read_local("errors.log"))

    def test_a_retirement_with_no_reason_still_ends_the_fact(self):
        self.add()
        self.more(event("fact.retired", 59, reason=None, ts="2099-01-01T00:00:00Z"))
        self.assertEqual(self.store().facts()[FACT]["status"], "retired")

    def test_a_line_cannot_set_what_the_fold_works_out(self):
        self.more(event("fact.added", 0, status="retired", violations=5, promoted=True, stale=True, changed=5,
                        last_violation=5, ended=5, back={"x": 1}, superseded_by=OTHER))
        state = self.store().facts()[FACT]
        self.assertEqual((state["status"], state["violations"], state["promoted"], state["stale"]),
                         ("active", 0, False, False))
        self.assertEqual([name for name in ("changed", "last_violation", "ended", "back", "superseded_by")
                          if name in state], [])

    def test_two_facts_that_replace_each_other_do_not_both_vanish(self):
        self.more(event("fact.added", 0, FACT, supersedes=OTHER), event("fact.added", 1, OTHER, supersedes=FACT))
        self.assertEqual([state["fact"] for state in self.store().current()], [FACT])

    def test_three_facts_that_replace_each_other_in_a_circle_do_not_all_vanish(self):
        third = "f-0000000c"
        self.more(event("fact.added", 0, FACT, supersedes=OTHER), event("fact.added", 1, OTHER, supersedes=third),
                  event("fact.added", 2, third, supersedes=FACT))
        self.assertEqual([state["fact"] for state in self.store().current()], [FACT])
        # A plain chain is still a chain: the newest stands.
        self.put(os.path.join(".facts", "events.jsonl"), "")
        self.more(event("fact.added", 0, FACT), event("fact.added", 1, OTHER, supersedes=FACT),
                  event("fact.added", 2, third, supersedes=OTHER))
        self.assertEqual([state["fact"] for state in self.store().current()], [third])

    def test_a_file_with_no_end_is_not_read_to_the_end(self):
        from facts import anchors
        if os.path.exists("/dev/zero"):
            self.assertIsNone(anchors._read("/dev/zero"))
            self.assertIsNone(lifetime._in_file("/dev/zero", "x"))
        self.assertEqual(anchors.living(self.store(), {"anchors": [{"path": "/dev/zero"}, {"path": "../x"}]}), [])

    def test_a_line_that_stands_twice_counts_once(self):
        self.add(matchers={"commands": ["npm"], "forbid_commands": ["npm"]})
        self.store().append("fact.violated", fact=FACT, tool="Bash", matched="npm")
        last = self.read(".facts", "events.jsonl").splitlines()[-1]
        self.more(last.encode("utf-8"), b"  " + last.encode("utf-8"))
        state = self.store().facts()[FACT]
        self.assertEqual((state["violations"], state["promoted"]), (1, False))
        # A second breach is another event, with its own id, and counts.
        self.store().append("fact.violated", fact=FACT, tool="Bash", matched="npm")
        self.assertEqual(self.store().facts()[FACT]["violations"], 2)

    def test_a_last_line_cut_short_does_not_swallow_the_next_event(self):
        self.add()
        text = self.read(".facts", "events.jsonl")
        for cut in (text.rstrip("\n").encode("utf-8"), text.encode("utf-8") + b'{"v": 1, "id": "e-12',
                    text.encode("utf-8") + b'{"text": "caf\xc3'):
            with open(self.path(".facts", "events.jsonl"), "wb") as handle:
                handle.write(cut)
            self.add(OTHER, text="Use port 3001.")
            self.assertEqual(sorted(self.store().facts()), [FACT, OTHER])

    def test_a_line_cannot_make_git_write_a_file(self):
        self.put("victim.txt", "precious\n")
        self.more(event("fact.added", 0, anchors=[{"path": "gone.ts", "hash": "00000000",
                                                   "commit": "--output=%s" % self.path("victim.txt")}]))
        dispatcher.handle("SessionStart", {"session_id": "s1"}, self.store())
        self.assertEqual(self.read("victim.txt"), "precious\n")
        # A stored anchor that did not come through the log (a waiting remark) is refused where git is called.
        from facts import anchors
        self.assertIsNone(anchors.follow(self.store(), {"path": "gone.ts", "commit": "--output=x"}))

    def test_the_author_name_in_the_environment_is_not_a_secret(self):
        environ = {"GIT_AUTHOR_NAME": "Test Person", "npm_config_init_author_name": "Test Person"}
        self.assertEqual(secrets.environ_values(environ), set())
        self.store(environ).append("fact.added", fact=FACT, source="user-quote", **helper.fact())
        # Other names with `auth` in them are guarded as before.
        self.assertEqual(secrets.environ_values({"AUTHORIZATION": "hunter2hunter2", "X_AUTH": "hunter2hunter2",
                                                 "AUTHORITY_PIN": "hunter2hunter2"}), {"hunter2hunter2"})

    def test_an_event_is_written_or_refused_never_both(self):
        # FACTS.md cannot be written here: its header holds a guarded value. The event still counts,
        s = self.store({"NOTE_SECRET": "Do not edit"})
        made = s.append("fact.added", fact=FACT, source="user-quote", **helper.fact())
        self.assertEqual([item["id"] for item in s.events()], [made["id"]])
        self.assertFalse(os.path.exists(self.path(".facts", "FACTS.md")))
        self.assertIn("FACTS.md SecretRefused", s.read_local("errors.log"))
        # and the next session starts all the same.
        dispatcher.handle("SessionStart", {"session_id": "s1"}, s)

    def test_a_list_that_cannot_be_read_or_written_does_not_fail_the_append(self):
        self.add()
        with open(self.path(".facts", "FACTS.md"), "wb") as handle:
            handle.write(b"\xff\xfe merged badly")
        self.add(OTHER, text="Use port 3001.")
        self.assertIn("Use port 3001.", self.read(".facts", "FACTS.md"))
        # A text that cannot be written as UTF-8 (half of a pair) came in with a merge.
        self.more(b'{"text": "bad \\ud83d here", ' + json.dumps(event("fact.added", 9, "f-0000000c"))[1:].replace(
            '"text": "We use pnpm, never npm.", ', "").encode("utf-8"))
        made = self.store().append("fact.retired", fact=FACT, reason="x")
        self.assertIn(made["id"], self.read(".facts", "events.jsonl"))
        self.assertIn("bad ? here", self.read(".facts", "FACTS.md"))   # the list is still made
        self.assertEqual([name for name in os.listdir(self.path(".facts")) if name.endswith(".tmp")], [])


class FoldLaws(unittest.TestCase):
    def test_every_short_history_of_one_fact_keeps_the_rules(self):
        # Every order of up to four events after the fact is added: 9 + 81 + 729 + 6561 histories.
        kinds = [kind for kind in TYPES if kind.startswith("fact.") and kind != "fact.added"]
        for length in range(1, 5):
            for history in itertools.product(kinds, repeat=length):
                events = [event("fact.added", 0)] + [event(kind, n + 1) for n, kind in enumerate(history)]
                before = None
                for upto in range(1, len(events) + 1):
                    state = store.fold(events[:upto])[FACT]
                    self.assertIn(state["status"], STATUSES)
                    self.assertEqual(state["violations"], history[:upto - 1].count("fact.violated"))
                    if before is not None:
                        if before["status"] in store.ENDS.values():   # ended stays ended, as it ended
                            self.assertEqual((state["status"], state["ended"]), (before["status"], before["ended"]))
                        self.assertGreaterEqual(state["promoted"], before["promoted"])   # never taken back
                    self.assertEqual(state["promoted"], "fact.promoted" in history[:upto - 1]
                                     or state["violations"] >= store.PROMOTE_AT)
                    before = state

    def test_the_order_of_lines_does_not_matter_when_the_times_differ(self):
        # Events of the same second are taken in file order: a merge keeps each side's order.
        rng = random.Random(20261208)
        kinds = [kind for kind in TYPES if kind != "fact.added"]
        for _ in range(300):
            facts = ["f-0000000%d" % n for n in range(rng.randint(1, 3))]
            events = [event("fact.added", n, fact, tier=rng.choice(["active", "pending"]),
                            **({"supersedes": rng.choice(facts)} if rng.random() < 0.4 else {}))
                      for n, fact in enumerate(facts)]
            events += [event(rng.choice(kinds), n + 3, rng.choice(facts)) for n in range(rng.randint(0, 8))]
            wanted = store.fold(events)
            self.assertTrue(all(state["status"] in STATUSES for state in wanted.values()))
            mixed = list(events)
            rng.shuffle(mixed)
            self.assertEqual(store.fold(mixed), wanted)


class DamagedLog(helper.ProjectCase):
    """No line that `taken` lets through may stop a hook, a list or a tool of the server."""
    git = True

    def test_no_damaged_log_stops_the_fold_the_lists_or_a_hook(self):
        from facts import server
        rng = random.Random(20261208)
        os.mkdir(self.path("api"))
        self.put(os.path.join("api", "users.ts"), "x\n")
        payloads = [("SessionStart", {}), ("UserPromptSubmit", {"prompt": "install the package with npm in api/"}),
                    ("PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "npm install"}}),
                    ("PreToolUse", {"tool_name": "Edit", "tool_input": {
                        "file_path": self.path("api", "users.ts"), "old_string": "x", "new_string": "console.log"}})]
        through = 0
        environ, os.environ["CLAUDE_PROJECT_DIR"] = os.environ.get("CLAUDE_PROJECT_DIR"), self.project
        self.addCleanup(lambda: os.environ.pop("CLAUDE_PROJECT_DIR") if environ is None
                        else os.environ.update(CLAUDE_PROJECT_DIR=environ))
        for round_ in range(400):
            events = [event("fact.added", 0, always=True, matchers={"commands": ["npm"], "forbid_commands": ["npm"]}),
                      event("fact.added", 1, OTHER, supersedes=FACT, matchers={"paths": ["api/"], "forbid": ["console.log"]},
                            anchors=[{"path": "api", "hash": "0a"}])]
            for n in range(rng.randint(1, 6)):
                events.append(damaged(rng, event(rng.choice(TYPES), n + 2, rng.choice([FACT, OTHER, "f-0000000c"]))))
            with open(self.path(".facts-log"), "w", encoding="utf-8") as handle:
                handle.write("".join(json.dumps(made) + "\n" for made in events))
            os.makedirs(self.path(".facts"), exist_ok=True)
            os.replace(self.path(".facts-log"), self.path(".facts", "events.jsonl"))
            s = self.store()
            facts = s.facts()
            through += len(s.events()) - 2
            render.facts_md(s.current())
            for state in facts.values():
                self.assertIn(state["status"], STATUSES)
                render.fact_line(state), render.history_line(state, facts), render.scope_of(state)
                render.notice(state), render.stale(state, "x"), render.ended(state, "x")
            if round_ % 4 == 0:   # the hooks and the server's tools are slower: every fourth log
                for name, fields in payloads:
                    dispatcher.handle(name, dict(fields, session_id="s%d" % round_), self.store())
                for arguments in ({}, {"history": True}, {"about": "npm"}):
                    server.list_facts(arguments)
                for identity in list(facts)[:2]:
                    try:
                        server.forget({"id": identity})
                    except server.Refused:
                        pass
        self.assertGreater(through, 400)   # the damage is not all thrown out: much of it reaches the code


COMMANDS = ["npm test", "make test", "npm run build", "make build", "npm install", "ls", "git status",
            "npm test 2>&1 | tail -5", "npm run build | tail; echo ---; npm run build:css | tail", "pytest -q",
            "cd web && npm test", "sleep 5 &", "", None, 5]
OUTPUTS = ["", "ok", "3 passed", "1 failed", "npm ERR! Missing script", "exit code 0", "FAILED\n---\ndone"]


class LessonRecord(helper.ProjectCase):
    """`lessons.advance` is the whole rule of the record; these hold for any run of tool calls."""

    def step(self, rng, state, tool=None, failed=None):
        tool = tool or rng.choice(["Bash"] * 4 + ["Edit", "Write"])
        tool_input = {"command": rng.choice(COMMANDS), "run_in_background": rng.random() < 0.05} \
            if tool == "Bash" else {"file_path": "a.py"}
        failed = rng.random() < 0.4 if failed is None else failed
        return lessons.advance(state, tool, tool_input, rng.choice(OUTPUTS), failed, rng.random() < 0.05,
                               lambda command: False)

    def empty(self):
        return lessons._load(self.store(), "s1")

    def test_the_record_stays_small_and_can_always_be_written(self):
        rng = random.Random(20261208)
        for _ in range(200):
            state, nudges = self.empty(), 0
            for n in range(rng.randint(1, 80)):
                nudges += 1 if self.step(rng, state) else 0
                self.assertEqual(state["n"], n + 1)
                self.assertLessEqual(len(state["failed"]), lessons.KEPT + 1)
                self.assertLessEqual(len(state["found"]), lessons.KEPT)
                self.assertTrue(all(state["n"] - item["at"] <= lessons.WINDOW for item in state["failed"]))
                json.dumps(state)
            self.assertLessEqual(nudges, lessons.NUDGE_LIMIT)
            self.assertEqual(nudges, len(state["nudged"]))

    def test_after_an_edit_no_pass_is_strong_evidence(self):
        rng = random.Random(20261208)
        for _ in range(300):
            state = self.empty()
            for _ in range(rng.randint(1, 40)):
                # Every command that passes follows an edit: whatever failed before, the fix may be the edit.
                if rng.random() < 0.5:
                    self.step(rng, state, tool="Bash", failed=True)
                else:
                    self.step(rng, state, tool="Edit", failed=False)
                    self.step(rng, state, tool="Bash", failed=False)
            self.assertEqual([item for item in state["found"] if item["strong"]], [])

    def test_an_edit_or_a_first_command_never_nudges(self):
        rng = random.Random(20261208)
        for _ in range(300):
            self.assertIsNone(self.step(rng, self.empty()))
            state = self.empty()
            for _ in range(10):
                self.step(rng, state)
            self.assertIsNone(self.step(rng, state, tool="Edit"))

    def test_a_damaged_record_is_read_as_far_as_it_holds(self):
        rng = random.Random(20261208)
        store_ = self.store()
        for _ in range(300):
            state = {"n": rng.choice(JUNK), "edit": rng.choice(JUNK), "step": 3, "nudged": rng.choice(JUNK),
                     "failed": rng.choice(JUNK + [[{"check": "test", "at": 1}, {"at": "x"}, 5]]),
                     "found": rng.choice(JUNK + [[{"key": "v-1"}, {"key": 5, "name": "x"}, None]])}
            store_.write_local(store_.session_file("s1", lessons.STATE), json.dumps(rng.choice([state, 5, [state]])))
            lessons.found(store_, "s1")
            lessons.set_event(store_, "s1", "v-1", "e-1")
            for _ in range(5):
                self.step(rng, lessons._load(store_, "s1"))


if __name__ == "__main__":
    unittest.main()
