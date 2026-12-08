import unittest

import helper
from facts import recall

PNPM = dict(fact="f-00000001", ts="2026-12-01T10:00:00Z", kind="rule", text="Packages are installed with pnpm, never npm.",
            matchers={"commands": ["npm"], "keywords": ["install", "dependency"]})
API = dict(fact="f-00000002", ts="2026-12-02T10:00:00Z", kind="rule",
           text="Handlers in api/ return Result and never throw.", matchers={"paths": ["api/"]})
P = "/work/shop"


class Paths(unittest.TestCase):
    def test_folder_patterns(self):
        for pattern in ("api/", "api", "api/**", "./api/**".lstrip("./")):
            self.assertTrue(recall.path_matches(pattern, "api/users.ts"), pattern)
            self.assertTrue(recall.path_matches(pattern, "api/v2/users.ts"), pattern)
            self.assertFalse(recall.path_matches(pattern, "web/api.ts"), pattern)
            self.assertFalse(recall.path_matches(pattern, "apis/users.ts"), pattern)

    def test_globs(self):
        self.assertTrue(recall.path_matches("api/*.ts", "api/users.ts"))
        self.assertFalse(recall.path_matches("api/*.ts", "api/v2/users.ts"))
        self.assertTrue(recall.path_matches("src/**/*.sql", "src/db/migrations/001.sql"))
        self.assertTrue(recall.path_matches("src/**/*.sql", "src/001.sql"))
        self.assertFalse(recall.path_matches("src/**/*.sql", "db/001.sql"))

    def test_a_name_without_a_slash_matches_at_any_depth(self):
        self.assertTrue(recall.path_matches("*.sql", "db/migrations/001.sql"))
        self.assertTrue(recall.path_matches("Makefile", "tools/Makefile"))
        self.assertFalse(recall.path_matches("*.sql", "db/001.sqlite"))

    def test_relative(self):
        self.assertEqual(recall.relative(P + "/api/users.ts", P), "api/users.ts")
        self.assertEqual(recall.relative("api/../web/a.ts", P), "web/a.ts")
        self.assertIsNone(recall.relative("/etc/hosts", P))
        self.assertIsNone(recall.relative(P + "/../other/a.ts", P))
        self.assertIsNone(recall.relative(None, P))

    def test_paths_in_text(self):
        self.assertEqual(recall.paths_in("fix api/users.ts and look at src/, please.", P), ["api/users.ts", "src"])
        self.assertEqual(recall.paths_in("fix %s/api/users.ts" % P, P), ["api/users.ts"])
        self.assertEqual(recall.paths_in("no paths here", P), [])


class Commands(unittest.TestCase):
    def test_prefix_of_any_command_in_the_line(self):
        for line in ("npm install", "npm", "cd web && npm ci", "CI=1 npm test", "sudo npm i -g x",
                     "/usr/bin/npm install", "ls; npm run build | tee log"):
            self.assertTrue(recall.command_matches("npm", line), line)
        for line in ("pnpm install", "echo npm", "npmx install", "cat npm.txt"):
            self.assertFalse(recall.command_matches("npm", line), line)

    def test_two_word_prefix_and_glob(self):
        self.assertTrue(recall.command_matches("git push", "git push origin main"))
        self.assertFalse(recall.command_matches("git push", "git pull"))
        self.assertTrue(recall.command_matches("git push * --force", "git push origin --force"))
        self.assertFalse(recall.command_matches("git push * --force", "git push origin"))


class Scoring(unittest.TestCase):
    def test_keyword_in_the_request(self):
        self.assertGreaterEqual(recall.score_prompt(PNPM, "please install lodash", P), 3)
        self.assertGreaterEqual(recall.score_prompt(PNPM, "add a new dependency for dates", P), 3)
        self.assertGreaterEqual(recall.score_prompt(PNPM, "installing left-pad now", P), 3)

    def test_command_named_in_the_request(self):
        self.assertGreaterEqual(recall.score_prompt(PNPM, "add lodash with npm", P), 3)

    def test_unrelated_request_stays_below_the_minimum(self):
        self.assertLess(recall.score_prompt(PNPM, "rename the header component", P), recall.MINIMUM)
        self.assertLess(recall.score_prompt(API, "rename the header component", P), recall.MINIMUM)
        self.assertLess(recall.score_prompt(API, "what does this project do", P), recall.MINIMUM)

    def test_path_named_in_the_request(self):
        self.assertGreaterEqual(recall.score_prompt(API, "add a route in api/orders.ts", P), 4)
        self.assertLess(recall.score_prompt(API, "add a page in web/orders.ts", P), recall.MINIMUM)

    def test_body_words_alone_need_three(self):
        fact = dict(API, matchers={})
        self.assertGreaterEqual(recall.score_prompt(fact, "should handlers return a Result or throw?", P), 3)
        self.assertLess(recall.score_prompt(fact, "what do handlers do", P), 3)

    def test_tool_on_a_file(self):
        for tool in ("Read", "Edit", "Write"):
            self.assertEqual(recall.score_tool(API, tool, {"file_path": P + "/api/users.ts"}, P), 4)
            self.assertEqual(recall.score_tool(API, tool, {"file_path": P + "/web/users.ts"}, P), 0)
        self.assertEqual(recall.score_tool(API, "Grep", {"pattern": "x", "path": "api"}, P), 4)
        self.assertEqual(recall.score_tool(API, "Read", {"file_path": "/etc/api/users.ts"}, P), 0)

    def test_tool_running_a_command(self):
        self.assertGreaterEqual(recall.score_tool(PNPM, "Bash", {"command": "npm install lodash"}, P), 4)
        self.assertEqual(recall.score_tool(PNPM, "Bash", {"command": "ls -la"}, P), 0)
        self.assertEqual(recall.score_tool(API, "Bash", {"command": "sed -i s/a/b/ api/users.ts"}, P), 4)

    def test_odd_tool_input(self):
        self.assertEqual(recall.score_tool(API, "Read", None, P), 0)
        self.assertEqual(recall.score_tool(API, "Bash", {"command": 7}, P), 0)
        self.assertEqual(recall.score_tool(API, "WebFetch", {"url": "x"}, P), 0)


class Ranking(unittest.TestCase):
    def test_minimum_then_score_then_hard_rules_then_newer(self):
        old = dict(fact="f-1", ts="2026-12-01T00:00:00Z")
        new = dict(fact="f-2", ts="2026-12-05T00:00:00Z")
        hard = dict(fact="f-3", ts="2026-11-01T00:00:00Z", enforcement="block",
                    matchers={"forbid_commands": ["npm"]})
        low = dict(fact="f-4", ts="2026-12-06T00:00:00Z")
        top = dict(fact="f-5", ts="2026-10-01T00:00:00Z")
        ranked = recall.rank([(4, old), (4, new), (4, hard), (2, low), (7, top)])
        self.assertEqual([fact["fact"] for fact in ranked], ["f-5", "f-3", "f-2", "f-1"])


class Seen(helper.ProjectCase):
    def test_each_fact_once_per_session_until_forgotten(self):
        store = self.store()
        self.assertEqual(recall.seen(store, "s1"), set())
        recall.mark_seen(store, "s1", [PNPM])
        recall.mark_seen(store, "s1", [API])
        self.assertEqual(recall.seen(store, "s1"), {"f-00000001", "f-00000002"})
        self.assertEqual(recall.seen(store, "s2"), set())
        self.assertEqual(recall.seen(store, "s1", agent="a1"), set())
        recall.forget_seen(store, "s1")
        self.assertEqual(recall.seen(store, "s1"), set())


if __name__ == "__main__":
    unittest.main()
