"""The shape of the plugin, kept by tests: who may write, who imports whom, and what is said once.

When one of these fails because the design changed on purpose, change the table here in the same
commit, so that the change is seen. They read the source; nothing is run.
"""
import ast
import json
import os
import unittest

import helper
from facts import gate, lifetime, server, store

FACTS = os.path.join(helper.PLUGIN, "facts")

# Which modules of the plugin each module imports when it is loaded. `dispatcher` and `server` are started
# as scripts with `python3 -I`: they load the standard library only, and the plugin inside their functions.
IMPORTS = {
    "__init__": [], "typed": [], "secrets": [], "settings": [], "strategies/base": [],
    "dispatcher": [], "server": [],
    "anchors": ["typed"], "lifetime": ["typed"], "pending": ["typed"], "render": ["lifetime"], "recall": ["render", "typed"],
    "lessons": ["recall", "secrets", "typed"], "store": ["render", "secrets", "typed"],
    "blocking": ["lessons", "recall", "render", "store", "typed"],
    "gate": ["anchors", "lessons", "lifetime", "recall", "secrets", "typed"],
    "strategies/rules": ["base", "blocking", "gate", "recall", "render"], "strategies/__init__": ["rules"],
}
# Which module writes which event. One owner each, but for the two a person's answer in a form also writes.
WRITERS = {
    "fact.added": ["server"], "fact.confirmed": ["server"], "fact.retired": ["server"],
    "lesson.evidence": ["server"], "fact.expired": ["lifetime"], "fact.stale": ["anchors"],
    "fact.unstale": ["anchors", "server"], "fact.anchor_moved": ["anchors", "server"],
    "fact.violated": ["blocking"], "fact.promoted": ["blocking"], "fact.allowed_once": ["blocking"],
}
# Events that are kept for the record and change no fact.
LOG_ONLY = ["fact.allowed_once", "lesson.evidence"]
# Calls that change the file system or start a program. Only the store makes them.
OUTWARD = {"os.remove", "os.unlink", "os.replace", "os.rename", "os.open", "os.makedirs", "os.mkdir", "os.symlink",
           "os.rmdir", "os.system", "shutil.rmtree", "shutil.move", "shutil.copy", "subprocess.run",
           "subprocess.Popen", "subprocess.call", "subprocess.check_output"}


def modules():
    found = {}
    for folder, _, names in os.walk(FACTS):
        for name in names:
            if name.endswith(".py"):
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as handle:
                    found[os.path.relpath(path, FACTS)[:-3].replace(os.sep, "/")] = ast.parse(handle.read())
    return found


def dotted(call):
    target = call.func
    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
        return "%s.%s" % (target.value.id, target.attr)
    return target.id if isinstance(target, ast.Name) else getattr(target, "attr", "")


def calls(tree):
    return [node for node in ast.walk(tree) if isinstance(node, ast.Call)]


class Shape(unittest.TestCase):
    def test_who_imports_whom_is_as_the_table_says_and_has_no_circle(self):
        found = {}
        for name, tree in modules().items():
            mine = set()
            for node in tree.body:
                if isinstance(node, ast.ImportFrom) and node.level:
                    mine.update([node.module.split(".")[-1]] if node.module else [item.name for item in node.names])
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    named = [node.module or ""] if isinstance(node, ast.ImportFrom) else [item.name for item in node.names]
                    self.assertFalse([item for item in named if item.split(".")[0] in ("facts", "fastjsonschema")],
                                     "%s loads the plugin or the validator when it starts" % name)
            found[name] = sorted(mine)
        self.assertEqual(found, IMPORTS)
        short = dict((name.split("/")[-1] if name != "strategies/__init__" else "strategies", needs)
                     for name, needs in found.items() if name != "__init__")
        done = set()
        while len(done) < len(short):   # every module can be loaded after the ones it needs
            ready = [name for name, needs in short.items() if name not in done and set(needs) <= done]
            self.assertTrue(ready, "a circle among: %s" % sorted(set(short) - done))
            done.update(ready)

    def test_only_the_store_writes_files_or_starts_a_program(self):
        found = []
        for name, tree in modules().items():
            if name == "store":
                continue
            for call in calls(tree):
                mode = call.args[1] if len(call.args) > 1 else next(
                    (word.value for word in call.keywords if word.arg == "mode"), None)
                writes = dotted(call) == "open" and (not isinstance(mode, ast.Constant)
                                                     or set(str(mode.value)) & set("wax+")) and mode is not None
                if dotted(call) in OUTWARD or writes or getattr(call.func, "attr", "") in ("write_text", "write_bytes"):
                    found.append("%s:%d %s" % (name, call.lineno, dotted(call)))
        self.assertEqual(found, [])

    def test_each_event_is_written_where_the_table_says(self):
        found = {}
        for name, tree in modules().items():
            for call in calls(tree):
                if getattr(call.func, "attr", "") == "append" and call.args and isinstance(call.args[0], ast.Constant) \
                        and str(call.args[0].value).startswith(("fact.", "lesson.")):
                    found.setdefault(call.args[0].value, set()).add(name)
        self.assertEqual(dict((kind, sorted(names)) for kind, names in found.items()), WRITERS)


class SaidOnce(unittest.TestCase):
    """The schema is what the plugin writes. What the code and the tools say about it must agree."""

    def setUp(self):
        with open(store.SCHEMA_PATH, encoding="utf-8") as handle:
            self.schema = json.load(handle)
        self.fields = self.schema["properties"]
        self.remember = next(tool for tool in server.TOOLS if tool["name"] == "remember")["inputSchema"]["properties"]

    def test_every_event_of_the_schema_is_written_somewhere_and_folded_or_only_logged(self):
        kinds = self.fields["type"]["enum"]
        self.assertEqual(sorted(kinds), sorted(WRITERS))
        self.assertTrue(set(store.ENDS) <= set(kinds))
        # A fact that waits, is flagged and has an anchor: every event that is folded changes something in it.
        base = [dict(helper.fact(tier="pending", anchors=[{"path": "api"}]), type="fact.added", fact="f-0000000a",
                     ts="2026-12-08T10:00:00Z", author="Test Person"),
                {"type": "fact.stale", "fact": "f-0000000a", "ts": "2026-12-08T10:00:01Z", "reason": "x"}]
        more = {"fact.anchor_moved": {"from": "api", "to": "http"}, "fact.stale": {"reason": "y"}}
        folded = []
        for kind in kinds:
            made = dict({"type": kind, "fact": "f-0000000a", "ts": "2026-12-08T10:00:02Z"}, **more.get(kind, {}))
            if kind != "fact.added" and store.fold(base + [made]) != store.fold(base):
                folded.append(kind)
        self.assertEqual(sorted(set(kinds) - set(folded) - {"fact.added"}), LOG_ONLY)

    def test_what_the_store_reads_covers_what_the_schema_writes(self):
        texts = [name for name, field in self.fields.items() if field.get("type") == "string" or "enum" in field]
        self.assertEqual(sorted(set(texts) - set(store._TEXT_FIELDS)), [])
        self.assertEqual(list(store.TIERS), self.fields["tier"]["enum"])
        for kind, needed in store._NEEDED.items():
            rule = next(item["then"] for item in self.schema["allOf"]
                        if item["if"]["properties"]["type"]["const"] == kind)
            self.assertTrue(set(needed) - {"author"} <= set(rule["required"]), kind)
        self.assertEqual(store._FACT_ID.pattern, self.fields["fact"]["pattern"])

    def test_the_limits_and_the_lists_are_the_same_everywhere(self):
        self.assertEqual({gate.TEXT_LENGTH}, {self.fields["text"]["maxLength"], self.remember["text"]["maxLength"]})
        for name in ("quote", "reason"):
            self.assertEqual(self.remember[name]["maxLength"], self.fields[name]["maxLength"], name)
        written = [item["properties"]["type"]["const"] for item in self.schema["definitions"]["lifetime"]["oneOf"]]
        self.assertEqual(list(lifetime.TYPES), written)
        self.assertEqual(self.remember["lifetime"]["properties"]["type"]["enum"], written)
        kinds = sorted(self.fields["matchers"]["properties"])
        self.assertEqual(sorted(gate.MATCHER_KINDS), kinds)
        self.assertEqual(sorted(self.remember["matchers"]["properties"]), kinds)
        self.assertEqual(self.remember["kind"]["enum"], self.fields["kind"]["enum"])


if __name__ == "__main__":
    unittest.main()
