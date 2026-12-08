import json
import unittest

import helper
from facts import store


def event(**changes):
    base = {"v": 1, "id": "e-0123456789abcdef", "type": "fact.retired", "fact": "f-0a1b2c3d",
            "ts": "2026-12-06T14:04:49Z", "session": "s", "author": "Test Person", "branch": "main",
            "source": "system", "reason": "no longer true"}
    base.update(changes)
    return {name: value for name, value in base.items() if value is not None}


def added(**changes):
    fields = helper.fact(**changes)
    fields.setdefault("source", "user-quote")
    return event(type="fact.added", **fields)


class Schema(unittest.TestCase):
    def ok(self, item):
        store._validate(item)
        # What the store writes it must also read back, or a fact would be saved and never seen.
        self.assertIsNotNone(store.taken(item), item)

    def bad(self, item):
        with self.assertRaises(store.InvalidEvent):
            store._validate(item)

    def test_schema_file_is_draft_07(self):
        with open(store.SCHEMA_PATH, encoding="utf-8") as handle:
            self.assertIn("draft-07", json.load(handle)["$schema"])

    def test_every_event_type_has_a_valid_form(self):
        self.ok(added())
        self.ok(added(supersedes="f-11111111", always=True, enforcement="block", matchers=None,
                      anchors=[{"path": "api/a.py", "symbol": "handler", "hash": "0a1b2c3d4e", "commit": "abc1234"}]))
        self.ok(event(type="fact.confirmed", reason=None, source="user-quote"))
        self.ok(event(type="fact.confirmed", reason=None, text="Edited.", lifetime={"type": "session"}))
        self.ok(event(type="fact.retired"))
        self.ok(event(type="fact.expired"))
        self.ok(event(type="fact.violated", reason=None, tool="Bash", matched="npm"))
        self.ok(event(type="fact.promoted", reason=None))
        self.ok(event(type="fact.allowed_once", reason=None))
        self.ok(event(type="fact.stale"))
        self.ok(event(type="fact.unstale"))
        self.ok(event(type="fact.anchor_moved", reason=None, **{"from": "api/a.py", "to": "http/a.py"}))
        self.ok(event(type="lesson.evidence", reason=None, fact=None, source="evidence",
                      check="npm", failed="npm test", passed="make test"))

    def test_every_lifetime(self):
        for lifetime in ({"type": "permanent"}, {"type": "session"},
                         {"type": "until-date", "value": "2027-01-31"},
                         {"type": "until-branch-merged", "value": "redesign"},
                         {"type": "until-branch-deleted", "value": "redesign"},
                         {"type": "until-path-gone", "value": "pricing/"},
                         {"type": "until-text-gone", "value": "TODO(redesign)", "path": "pricing/page.tsx"},
                         {"type": "ask", "value": "the vendor has answered"}):
            self.ok(added(lifetime=lifetime))
        for lifetime in ({"type": "forever"}, {"type": "until-date"}, {"type": "until-date", "value": "soon"},
                         {"type": "permanent", "value": "x"}, "permanent"):
            self.bad(added(lifetime=lifetime))

    def test_envelope_is_required_and_strict(self):
        for missing in ("v", "id", "type", "fact", "ts", "session", "author", "branch", "source"):
            self.bad(event(**{missing: None}))
        self.bad(event(v=2))
        self.bad(event(id="7"))
        self.bad(event(type="fact.exploded"))
        self.bad(event(ts="2026-12-06 14:04"))
        self.bad(event(author="someone" + "@" + "example.org"))
        self.bad(event(source="claude"))
        self.bad(event(surprise="field"))

    def test_fields_of_another_type_are_refused(self):
        self.bad(event(type="fact.retired", tool="Bash"))
        self.bad(event(type="fact.promoted"))  # carries a reason
        self.bad(event(type="fact.retired", reason=None))
        self.bad(event(type="lesson.evidence", reason=None, source="evidence",
                       check="npm", failed="npm test", passed="make test"))  # carries a fact id

    def test_fact_rules(self):
        self.bad(added(source="system"))
        self.bad(added(kind="guideline"))
        self.bad(added(text="x" * 201))
        self.bad(added(text=None))
        self.bad(added(tier=None))
        self.bad(added(tier="maybe"))
        self.bad(added(matchers={"globs": ["a"]}))
        self.bad(added(matchers={"paths": ["a"] * 11}))
        self.bad(added(matchers={"paths": ["x" * 301]}))
        self.bad(added(anchors=[{"path": "a.py"}]))


if __name__ == "__main__":
    unittest.main()
