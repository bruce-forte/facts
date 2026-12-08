"""The log as it really arrives: merged, edited by hand, written by two hooks at once.

Random cases use a fixed seed, so a failure can be run again.
"""
import itertools
import json
import os
import random
import unittest

import helper
from facts import lessons, render, secrets, store

FACT = "f-0000000a"
TYPES = ["fact.added", "fact.confirmed", "fact.retired", "fact.expired", "fact.violated", "fact.promoted",
         "fact.allowed_once", "fact.stale", "fact.unstale", "fact.anchor_moved", "lesson.evidence"]
JUNK = [None, 5, 1.5, True, "", "x", [], ["x"], [5], {}, {"x": 5}, {"path": 5}, [{"path": "a"}], [None]]


def event(kind, second, fact=FACT, **fields):
    made = {"v": 1, "id": "e-%016x" % random.getrandbits(64), "type": kind, "fact": fact,
            "ts": "2026-12-08T10:00:%02dZ" % second, "session": "s", "author": "Test Person", "branch": "main",
            "source": "system"}
    if kind == "fact.added":
        made.update(helper.fact())
    elif kind in ("fact.retired", "fact.expired", "fact.stale", "fact.unstale"):
        made["reason"] = "x"
    elif kind == "fact.violated":
        made.update(tool="Bash", matched="npm")
    elif kind == "fact.anchor_moved":
        made.update({"from": "api", "to": "http"})
    made.update(fields)
    return made


class LogAsItArrives(helper.ProjectCase):
    git = True

    def add(self, fact_id=FACT, **changes):
        return self.store().append("fact.added", fact=fact_id, source="user-quote", **helper.fact(**changes))

    def test_a_line_that_does_not_fit_is_skipped_and_the_rest_holds(self):
        self.add()
        bad = ['{"type": "fact.added"}', '{"type": "fact.added", "fact": "f-00000001", "ts": 5}',
               '{"type": "fact.retired", "fact": "%s"}' % FACT,
               '{"type": "fact.added", "fact": "f-00000002", "ts": "2026-01-01T00:00:00Z"}',
               '{"type": "fact.retired", "fact": "%s", "ts": "2026-01-01T00:00:00Z", "reason": ["x"]}' % FACT,
               '{"type": ["fact.added"], "ts": "2026-01-01T00:00:00Z"}']
        with open(self.path(".facts", "events.jsonl"), "a") as handle:
            handle.write("\n".join(bad) + "\n")
        self.assertEqual([state["fact"] for state in self.store().current()], [FACT])
        self.assertTrue(self.store().write_facts_md() in (True, False))

    def test_a_field_this_version_does_not_know_is_let_through(self):
        self.add()
        line = json.loads(self.read(".facts", "events.jsonl"))
        line.update(id="e-" + "1" * 16, fact="f-00000002", text="From a newer version.", confidence={"x": 1})
        with open(self.path(".facts", "events.jsonl"), "a") as handle:
            handle.write(json.dumps(line) + "\n" + json.dumps(dict(line, type="fact.future", id="e-" + "2" * 16)) + "\n")
        self.assertEqual(sorted(state["fact"] for state in self.store().current()), ["f-00000002", FACT])

    def test_a_line_that_stands_twice_counts_once(self):
        self.add(matchers={"commands": ["npm"], "forbid_commands": ["npm"]})
        self.store().append("fact.violated", fact=FACT, tool="Bash", matched="npm")
        text = self.read(".facts", "events.jsonl")
        with open(self.path(".facts", "events.jsonl"), "a") as handle:
            handle.write(text.splitlines()[-1] + "\n")
        state = self.store().facts()[FACT]
        self.assertEqual((state["violations"], state["promoted"]), (1, False))

    def test_a_last_line_cut_short_does_not_swallow_the_next_event(self):
        self.add()
        text = self.read(".facts", "events.jsonl")
        for cut in (text.rstrip("\n"), text + '{"v": 1, "id": "e-12'):
            self.put(os.path.join(".facts", "events.jsonl"), cut)
            self.add("f-0000000b", text="Use port 3001.")
            self.assertEqual(sorted(self.store().facts()), [FACT, "f-0000000b"])
            self.put(os.path.join(".facts", "events.jsonl"), text)

    def test_the_author_name_in_the_environment_is_not_a_secret(self):
        environ = {"GIT_AUTHOR_NAME": "Test Person", "npm_config_init_author_name": "Test Person"}
        self.assertEqual(secrets.environ_values(environ), set())
        self.store(environ).append("fact.added", fact=FACT, source="user-quote", **helper.fact())
        # Other names with `auth` in them are guarded as before.
        self.assertEqual(secrets.environ_values({"AUTHORIZATION": "hunter2hunter2", "X_AUTH": "hunter2hunter2",
                                                 "AUTHORITY_PIN": "hunter2hunter2"}), {"hunter2hunter2"})

    def test_an_event_is_written_or_refused_never_both(self):
        # FACTS.md cannot be written here: its header holds a guarded value. The event still counts.
        s = self.store({"NOTE_SECRET": "Do not edit"})
        made = s.append("fact.added", fact=FACT, source="user-quote", **helper.fact())
        self.assertEqual([item["id"] for item in s.events()], [made["id"]])
        self.assertFalse(os.path.exists(self.path(".facts", "FACTS.md")))
        self.assertIn("FACTS.md SecretRefused", s.read_local("errors.log"))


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
                    self.assertIn(state["status"], store.STATUSES)
                    self.assertEqual(state["violations"], history[:upto - 1].count("fact.violated"))
                    if before is not None:
                        if before["status"] in store.ENDS.values():   # ended stays ended, as it ended
                            self.assertEqual((state["status"], state["ended"]), (before["status"], before["ended"]))
                        self.assertGreaterEqual(state["promoted"], before["promoted"])   # never taken back
                    self.assertEqual(state["promoted"], "fact.promoted" in history[:upto - 1]
                                     or state["violations"] >= store.PROMOTE_AT)
                    before = state

    def test_the_order_and_the_doubling_of_lines_never_matter(self):
        rng = random.Random(20261208)
        kinds = [kind for kind in TYPES if kind != "fact.added"]
        for _ in range(300):
            facts = ["f-0000000%d" % n for n in range(rng.randint(1, 3))]
            events = [event("fact.added", n, fact, tier=rng.choice(["active", "pending"]),
                            **({"supersedes": rng.choice(facts)} if rng.random() < 0.4 else {}))
                      for n, fact in enumerate(facts)]
            events += [event(rng.choice(kinds), n + 3, rng.choice(facts)) for n in range(rng.randint(0, 8))]
            wanted = store.fold(events)
            mixed = events + rng.sample(events, rng.randint(0, len(events)))
            rng.shuffle(mixed)
            self.assertEqual(store.fold(mixed), wanted)

    def test_no_line_the_store_lets_through_breaks_the_fold_or_the_lists(self):
        rng = random.Random(20261208)
        for _ in range(3000):
            events = [event("fact.added", 0), event("fact.added", 1, "f-0000000b", supersedes=FACT)]
            for n in range(rng.randint(1, 6)):
                made = event(rng.choice(TYPES), n + 2, rng.choice([FACT, "f-0000000b", "f-0000000c"]))
                for _ in range(rng.randint(0, 3)):
                    name = rng.choice(sorted(made) + ["anchors", "matchers", "lifetime", "evidence", "always"])
                    if rng.random() < 0.3:
                        made.pop(name, None)
                    else:
                        made[name] = rng.choice(JUNK + [{"paths": 5}, {"type": 5}, {"type": "until-date", "value": 5}])
                events.append(made)
            facts = store.fold([made for made in events if store.readable(made)])
            current = [state for state in facts.values() if state["status"] == "active"]
            render.facts_md(current)
            for state in facts.values():
                self.assertIn(state["status"], store.STATUSES + (state.get("tier"),))
                render.fact_line(state), render.history_line(state, facts), render.scope_of(state)
                render.notice(state), render.stale(state, "x"), render.ended(state, "x")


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
