import os

import helper
from facts import pending, secrets


def waiting(**changes):
    fields = dict(kind="rule", text="Handlers are kept small.", quote="i think we should keep handlers small",
                  lifetime={"type": "permanent"}, matchers={"keywords": ["handler"]}, tier="active")
    fields.update(changes)
    return fields


class Pending(helper.ProjectCase):
    def setUp(self):
        helper.ProjectCase.setUp(self)
        self.store_ = self.store()

    def test_a_remark_waits_until_it_is_removed(self):
        item = pending.add(self.store_, waiting(), "s1", "user-quote")
        self.assertRegex(item["id"], "^p-[0-9a-f]{8}$")
        self.assertEqual((item["session"], item["source"], item["fact"]["text"]),
                         ("s1", "user-quote", "Handlers are kept small."))
        self.assertNotIn("tier", item["fact"])
        self.assertEqual(pending.items(self.store())[0], item)
        self.assertEqual(pending.find(self.store_, "handlers are  kept small")["id"], item["id"])
        pending.remove(self.store_, item["id"])
        self.assertEqual(pending.items(self.store_), [])
        self.assertFalse(os.path.exists(self.path(".facts", "local", "pending.jsonl")))

    def test_the_same_remark_waits_once(self):
        first = pending.add(self.store_, waiting(), "s1", "user-quote")
        again = pending.add(self.store_, waiting(text="handlers are kept small"), "s2", "user-quote")
        self.assertEqual(first["id"], again["id"])
        pending.add(self.store_, waiting(text="Tests sit next to the code."), "s2", "user-quote")
        self.assertEqual(len(pending.items(self.store_)), 2)

    def test_waiting_remarks_are_not_shared(self):
        pending.add(self.store_, waiting(), "s1", "user-quote")
        self.assertEqual(self.read(".facts", ".gitignore"), "*\n")
        self.assertFalse(os.path.exists(self.path(".facts", "events.jsonl")))
        self.assertFalse(self.store_.remove_if_unused())

    def test_a_secret_does_not_wait_either(self):
        with self.assertRaises(secrets.SecretRefused):
            pending.add(self.store_, waiting(text="The key is %s." % helper.FAKE_KEY), "s1", "user-quote")
        self.assertEqual(pending.items(self.store_), [])

    def test_a_no_is_remembered_as_hashes_only(self):
        self.assertFalse(pending.is_declined(self.store_, waiting()))
        pending.decline(self.store_, waiting())
        self.assertTrue(pending.is_declined(self.store_, waiting()))
        self.assertTrue(pending.is_declined(self.store_, waiting(text="Other words for it.")))
        self.assertTrue(pending.is_declined(self.store_, waiting(quote="keep handlers small please")))
        self.assertFalse(pending.is_declined(self.store_, waiting(text="Tests sit next to the code.",
                                                                  quote="tests sit next to the code")))
        kept = self.read(".facts", "local", "declined.jsonl")
        self.assertNotIn("andlers", kept)

    def test_three_forms_per_session(self):
        self.assertEqual([pending.form_allowed(self.store_, "s1") for _ in range(4)], [True, True, True, False])
        self.assertTrue(pending.form_allowed(self.store_, "s2"))
        self.assertEqual(pending.forms_shown(self.store_, "s1"), 3)


if __name__ == "__main__":
    import unittest
    unittest.main()
