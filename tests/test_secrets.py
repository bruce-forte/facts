import unittest

import helper
from facts import secrets


class Shapes(unittest.TestCase):
    def test_known_key_shapes_are_found(self):
        for text in (helper.FAKE_KEY, helper.FAKE_GITHUB, helper.FAKE_AWS, helper.FAKE_URL,
                     "Authorization: " + "Bearer " + "abc123def456ghi789jkl0",
                     "-----BEGIN RSA " + "PRIVATE KEY-----",
                     "set password = " + "correct-horse-battery"):
            self.assertTrue(secrets.scan("use %s for the api" % text), text)

    def test_reason_never_holds_the_value(self):
        for reason in secrets.scan("key is " + helper.FAKE_KEY):
            self.assertNotIn(helper.FAKE_KEY, reason)
        with self.assertRaises(secrets.SecretRefused) as caught:
            secrets.check("key is " + helper.FAKE_KEY)
        self.assertNotIn(helper.FAKE_KEY, str(caught.exception))

    def test_session_ids_in_the_environment_are_not_secrets(self):
        session = "123e4567-e89b-42d3-a456-426614174000"
        environ = {"CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS": session, "CLAUDE_CODE_SESSION_ID": session,
                   "OTHER_SESSION_ID": session}
        self.assertEqual(secrets.environ_values(environ), set())
        self.assertEqual(secrets.environ_values({"SESSION_TOKEN": session}), {session})

    def test_long_random_string_is_found(self):
        self.assertTrue(secrets.scan("the value is " + helper.FAKE_RANDOM))

    def test_ordinary_text_passes(self):
        for text in ("We use pnpm, never npm.",
                     "In api/ handlers return Result, never throw, because the client retries on 500.",
                     "Use port 3001 for now.",
                     "Run make test, not npm test: the suite needs the database container.",
                     "Leave pricing/ alone until the redesign branch is merged.",
                     "The token is read from the vault at start; never put it in the config file.",
                     "See https://example.com/docs/setup#install for the steps."):
            self.assertEqual(secrets.scan(text), [], text)

    def test_hashes_ids_and_paths_are_exempt(self):
        for text in ("commit 9f8e7d6c5b4a39281706f5e4d3c2b1a098765432 moved it",
                     "sha256 " + "0123456789abcdef" * 4,
                     "session 123e4567-e89b-42d3-a456-426614174000",
                     "fact f-0a1b2c3d, event e-0a1b2c3d4e5f6a7b",
                     "src/components/checkout/PaymentFormValidationHelpers2024.tsx",
                     "calculateMonthlyRecurringRevenueForAccount"):
            self.assertEqual(secrets.scan(text), [], text)


class KnownValues(helper.ProjectCase):
    def test_env_file_values_are_guarded(self):
        self.put(helper.ENV_FILE, "# comment\nexport API_TOKEN='tok-abc-12345'\nPORT=3000\n"
                                  "NODE_ENV=production\nLOG_DIR=/var/log/app\nSESSION_SALT=pepper99\n")
        self.put(helper.ENV_FILE + ".local", "MAGIC=Xk29fLq81Zp7Rw3\n")
        known = secrets.known_values(self.project, {})
        self.assertEqual(known, {"tok-abc-12345", "pepper99", "Xk29fLq81Zp7Rw3"})
        self.assertTrue(secrets.scan("call it with tok-abc-12345", known))
        self.assertEqual(secrets.scan("we deploy to production on port 3000", known), [])

    def test_environment_values_with_secret_names_are_guarded(self):
        environ = {"MY_API_KEY": "plainlookingvalue", "HOME": "/home/someone", "EDITOR": "nvim",
                   "CLAUDE_CODE_SESSION_ID": "123e4567-e89b-42d3-a456-426614174000",
                   "SSH_AUTH_SOCK": "/run/user/1000/agent.sock"}
        self.assertEqual(secrets.known_values(self.project, environ), {"plainlookingvalue"})

    def test_missing_folder_gives_nothing(self):
        self.assertEqual(secrets.env_file_values(self.path("nowhere")), set())


if __name__ == "__main__":
    unittest.main()
