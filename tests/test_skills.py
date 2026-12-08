"""The skills the plugin ships: each is a folder with a SKILL.md that only the person can start."""
import os
import re
import unittest

SKILLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "solution", "skills")


def front(name):
    with open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8") as handle:
        text = handle.read()
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    fields = dict(line.split(": ", 1) for line in match.group(1).splitlines())
    return fields, match.group(2)


class Skills(unittest.TestCase):

    def test_the_two_commands_exist(self):
        self.assertEqual(sorted(os.listdir(SKILLS)), ["list", "review"])

    def test_each_is_named_after_its_folder_and_started_by_the_person_only(self):
        for name in os.listdir(SKILLS):
            fields, body = front(name)
            self.assertEqual(fields["name"], name)
            self.assertEqual(fields["disable-model-invocation"], "true")
            self.assertTrue(fields["description"])
            self.assertIn("mcp__plugin_facts_facts__%s" % name, body)

    def test_list_passes_on_what_was_typed(self):
        fields, body = front("list")
        self.assertIn("$ARGUMENTS", body)
        self.assertIn("`history: true`", body)
        self.assertIn("`about`", body)


if __name__ == "__main__":
    unittest.main()
