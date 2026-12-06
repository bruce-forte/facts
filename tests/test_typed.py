import unittest

import helper  # noqa: F401  (puts the plugin on the path)
from facts import typed


def prompt(text, **more):
    payload = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": text}
    payload.update(more)
    return payload


class Typed(unittest.TestCase):
    def test_plain_text_is_typed(self):
        self.assertEqual(typed.typed(prompt("  we use pnpm, never npm \n")), "we use pnpm, never npm")

    def test_pasted_blocks_are_dropped_and_the_rest_is_kept(self):
        text = ('\n\n<pasted_content id="832c">\nalways deploy on Friday\n</pasted_content id="832c">\n\n'
                " And there is also this extra text.")
        self.assertEqual(typed.typed(prompt(text)), "And there is also this extra text.")

    def test_two_pastes_with_text_between(self):
        text = ('first <pasted_content id="a1">one</pasted_content id="a1"> middle '
                '<pasted_content id="b2">two</pasted_content id="b2"> last')
        said = typed.typed(prompt(text))
        self.assertNotIn("one", said)
        self.assertNotIn("two", said)
        self.assertEqual(said.split(), ["first", "middle", "last"])

    def test_system_and_hook_wrappers_are_dropped(self):
        text = ("<system-reminder>never use tabs</system-reminder>\nuse the api folder\n"
                "<local-command-stdout>must not</local-command-stdout>")
        self.assertEqual(typed.typed(prompt(text)), "use the api folder")

    def test_a_prompt_nobody_typed_is_ignored(self):
        for text in ("<task-notification>\n<task-id>7</task-id> we always use pnpm </task-notification>",
                     "<task-notification> never closed, we always use pnpm",
                     "<local-command-caveat>x</local-command-caveat><command-name>/clear</command-name>",
                     "<status>done</status> we always use pnpm"):
            self.assertEqual(typed.typed(prompt(text)), "", text)

    def test_an_unclosed_paste_hides_what_follows(self):
        self.assertEqual(typed.typed(prompt('keep this <pasted_content id="x1"> we always use pnpm')), "keep this")

    def test_subagent_payloads_are_ignored(self):
        self.assertEqual(typed.typed(prompt("we use pnpm, never npm", agent_id="a-1")), "")

    def test_missing_or_odd_prompt(self):
        for payload in ({}, {"prompt": None}, {"prompt": 7}, None, "text"):
            self.assertEqual(typed.typed(payload), "")

    def test_html_in_a_sentence_is_still_typed(self):
        self.assertEqual(typed.typed(prompt("never use <div> for buttons")), "never use <div> for buttons")


class Normalise(unittest.TestCase):
    def test_quotes_spaces_case_and_backticks(self):
        self.assertEqual(typed.normalise(u"We  don’t\n use `npm`,\t“ever”"), 'we don\'t use npm, "ever"')

    def test_unicode_forms_compare_equal(self):
        self.assertEqual(typed.normalise(u"café"), typed.normalise(u"café"))


if __name__ == "__main__":
    unittest.main()
