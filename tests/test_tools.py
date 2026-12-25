import os
import stat
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp import MCPManager
from plugins import PluginManager
from skills import SkillManager
from tools import ToolRegistry


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = Path(self.tmp.name) / "app"
        self.work = Path(self.tmp.name) / "work"
        self.app.mkdir()
        self.work.mkdir()
        (self.app / "assets").mkdir()
        shutil.copy(ROOT / "assets" / "opencode_tools.json", self.app / "assets" / "opencode_tools.json")
        shutil.copytree(ROOT / "assets", self.app / "assets", dirs_exist_ok=True)
        (self.app / "skills").mkdir()
        (self.app / "skills" / "demo").mkdir()
        (self.app / "skills" / "demo" / "SKILL.md").write_text(
            "---\nname: demo\ndescription: Demo skill\n---\nDo the demo.\n", encoding="utf-8",
        )
        (self.app / "plugins").mkdir()
        (self.app / "mcp.json").write_text('{"mcpServers": {}}', encoding="utf-8")
        self.config = {"cwd": str(self.work)}
        self.mcp = MCPManager(self.app)
        self.skills = SkillManager(self.app)
        self.plugins = PluginManager(self.app, {"config": self.config})
        self.registry = ToolRegistry(
            self.app, self.work, self.mcp, self.skills, self.plugins, self.config,
        )
        self.emitted = []

    def tearDown(self):
        self.tmp.cleanup()

    def emit(self, kind, data):
        self.emitted.append((kind, data))

    # ---------------------------------------------------------------- basics
    def test_definitions_and_unknown_tool(self):
        names = {t["function"]["name"] for t in self.registry.definitions()}
        for expected in ("read", "write", "edit", "patch", "glob", "grep", "shell",
                         "bash", "todowrite", "subagent", "task", "execute", "skill"):
            self.assertIn(expected, names)
        self.assertEqual(self.registry.execute("no_such_tool", {}), "Unknown tool: no_such_tool")

    def test_allowed_and_excluded_tools(self):
        explore = ToolRegistry(
            self.app, self.work, self.mcp, self.skills, self.plugins, self.config,
            allowed_tools={"read", "glob"},
        )
        names = {t["function"]["name"] for t in explore.definitions()}
        self.assertEqual(names, {"read", "glob"})
        self.assertIn("not available", explore.execute("write", {"path": "x", "content": "y"}))
        general = ToolRegistry(
            self.app, self.work, self.mcp, self.skills, self.plugins, self.config,
            exclude_tools={"subagent", "task", "question"},
        )
        names = {t["function"]["name"] for t in general.definitions()}
        self.assertFalse({"subagent", "task", "question"} & names)

    # ------------------------------------------------------------------ files
    def test_write_read(self):
        out = self.registry.execute("write", {"path": "sub/a.txt", "content": "line1\nline2\nline3\n"})
        self.assertIn("Wrote", out)
        out = self.registry.execute("read", {"path": "sub/a.txt", "offset": 1, "limit": 1})
        self.assertIn("2\tline2", out)
        self.assertNotIn("line1", out)
        self.assertNotIn("line3", out)
        self.assertIn("more lines", out)
        self.assertIn("File not found", self.registry.execute("read", {"path": "missing.txt"}))
        (self.work / "bin.dat").write_bytes(b"\x00\x01\x02")
        self.assertIn("Binary file", self.registry.execute("read", {"path": "bin.dat"}))

    def test_edit_normalises_smart_quotes_and_replace_all(self):
        path = self.work / "quote.txt"
        path.write_text("say \u201chello\u201d twice: hello\n", encoding="utf-8")
        out = self.registry.execute("edit", {
            "path": "quote.txt", "oldString": '"hello"', "newString": '"bye"',
        })
        self.assertIn("1 replacement", out)
        self.assertEqual(path.read_text(encoding="utf-8"), 'say "bye" twice: hello\n')

        path.write_text("a\na\n", encoding="utf-8")
        out = self.registry.execute("edit", {"path": "quote.txt", "oldString": "a", "newString": "b"})
        self.assertIn("Found 2 matches", out)
        out = self.registry.execute("edit", {
            "path": "quote.txt", "oldString": "a", "newString": "b", "replaceAll": True,
        })
        self.assertIn("2 replacements", out)
        self.assertEqual(path.read_text(encoding="utf-8"), "b\nb\n")
        self.assertIn("not found", self.registry.execute("edit", {
            "path": "quote.txt", "oldString": "zzz", "newString": "q",
        }))
        self.assertIn("must not be empty", self.registry.execute("edit", {
            "path": "quote.txt", "oldString": "", "newString": "q",
        }))

    def test_patch_add_update_move_delete(self):
        patch = (
            "*** Begin Patch\n"
            "*** Add File: p/new.txt\n"
            "+one\n"
            "+two\n"
            "*** End Patch\n"
        )
        out = self.registry.execute("patch", {"patchText": patch})
        self.assertIn("added p/new.txt", out)
        self.assertEqual((self.work / "p/new.txt").read_text(encoding="utf-8"), "one\ntwo\n")

        patch = (
            "```\n"
            "*** Begin Patch\n"
            "*** Update File: p/new.txt\n"
            "@@ two\n"
            "-two\n"
            "+TWO\n"
            "*** End Patch\n"
            "```\n"
        )
        out = self.registry.execute("patch", {"patchText": patch})
        self.assertIn("updated p/new.txt", out)
        self.assertEqual((self.work / "p/new.txt").read_text(encoding="utf-8"), "one\nTWO\n")

        # Anchor before the changed line.
        out = self.registry.execute("patch", {"patchText": (
            "*** Begin Patch\n"
            "*** Update File: p/new.txt\n"
            "@@ one\n"
            "-TWO\n"
            "+THREE\n"
            "*** End Patch\n"
        )})
        self.assertIn("updated p/new.txt", out)
        self.assertEqual((self.work / "p/new.txt").read_text(encoding="utf-8"), "one\nTHREE\n")

        # The anchor line itself can be part of the changed block.
        out = self.registry.execute("patch", {"patchText": (
            "*** Begin Patch\n"
            "*** Update File: p/new.txt\n"
            "@@ one\n"
            " one\n"
            "-THREE\n"
            "+FOUR\n"
            "*** End Patch\n"
        )})
        self.assertIn("updated p/new.txt", out)
        self.assertEqual((self.work / "p/new.txt").read_text(encoding="utf-8"), "one\nFOUR\n")

        # A hunk whose removed line does not match must not damage the file.
        out = self.registry.execute("patch", {"patchText": (
            "*** Begin Patch\n"
            "*** Update File: p/new.txt\n"
            "@@ one\n"
            "-WRONG\n"
            "+X\n"
            "*** End Patch\n"
        )})
        self.assertIn("not found", out)
        self.assertEqual((self.work / "p/new.txt").read_text(encoding="utf-8"), "one\nFOUR\n")
        # Restore for the move step.
        self.registry.execute("write", {"path": "p/new.txt", "content": "one\nTWO\n"})

        out = self.registry.execute("patch", {"patchText": (
            "*** Begin Patch\n"
            "*** Update File: p/new.txt\n"
            "*** Move to: p/moved.txt\n"
            "*** End Patch\n"
        )})
        self.assertIn("updated p/new.txt -> p/moved.txt", out)
        self.assertTrue((self.work / "p/moved.txt").is_file())
        self.assertFalse((self.work / "p/new.txt").exists())

        out = self.registry.execute("patch", {"patchText": (
            "*** Begin Patch\n"
            "*** Delete File: p/moved.txt\n"
            "*** End Patch\n"
        )})
        self.assertIn("deleted p/moved.txt", out)
        self.assertFalse((self.work / "p/moved.txt").exists())

        self.assertIn("missing", self.registry.execute("patch", {"patchText": "nope"}))
        self.assertIn("not found", self.registry.execute("patch", {"patchText": (
            "*** Begin Patch\n"
            "*** Update File: p/moved.txt\n"
            "@@ x\n"
            "-a\n"
            "+b\n"
            "*** End Patch\n"
        )}))

    # --------------------------------------------------------------- search
    def test_glob_and_grep(self):
        (self.work / "a.py").write_text("print('hello')\n", encoding="utf-8")
        (self.work / "b.txt").write_text("HELLO world\nsecond\n", encoding="utf-8")
        (self.work / ".hidden").write_text("secret\n", encoding="utf-8")
        (self.work / "d").mkdir()
        (self.work / "d" / "c.py").write_text("value = 42\n", encoding="utf-8")

        out = self.registry.execute("glob", {"pattern": "**/*"})
        self.assertIn("a.py", out)
        self.assertIn("d/c.py", out)
        self.assertNotIn(".hidden", out)
        out = self.registry.execute("glob", {"pattern": "**/*.py", "limit": 1})
        self.assertEqual(len([l for l in out.splitlines() if l.strip()]), 1)
        out = self.registry.execute("glob", {"pattern": "**/*", "hidden": True})
        self.assertIn(".hidden", out)
        self.assertIn("No files matched", self.registry.execute("glob", {"pattern": "**/*.zzz"}))

        out = self.registry.execute("grep", {"pattern": "hello"})
        self.assertIn("a.py:1:print('hello')", out)
        self.assertNotIn("b.txt", out)
        out = self.registry.execute("grep", {"pattern": "hello", "caseSensitive": False})
        self.assertIn("b.txt:1:HELLO world", out)
        out = self.registry.execute("grep", {"pattern": "hello", "include": "*.txt"})
        self.assertEqual(out, "No matches found")
        out = self.registry.execute("grep", {"pattern": "HELLO", "include": "*.txt", "literal": True})
        self.assertIn("b.txt", out)
        out = self.registry.execute("grep", {"pattern": "value = 4."})
        self.assertIn("d/c.py:1:value = 42", out)
        self.assertIn("No matches found", self.registry.execute("grep", {"pattern": "zzzzz"}))

    # ---------------------------------------------------------------- shell
    def test_shell_and_bash_alias(self):
        out = self.registry.execute("shell", {"command": "echo hi; echo err >&2; exit 3"})
        self.assertIn("hi", out)
        self.assertIn("err", out)
        self.assertIn("[exit code: 3]", out)
        out = self.registry.execute("shell", {"command": "sleep 5", "timeout": 1})
        self.assertIn("timed out after 1s", out)
        out = self.registry.execute("bash", {"command": "echo bash-ok", "timeout": 5000})
        self.assertIn("bash-ok", out)
        out = self.registry.execute("shell", {"command": "pwd", "workdir": str(self.work / "sub")})
        self.assertIn(str(self.work / "sub"), out)

    # -------------------------------------------------------------- network
    def test_webfetch_failure_is_reported(self):
        out = self.registry.execute("webfetch", {"url": "http://127.0.0.1:1/"})
        self.assertIn("webfetch failed", out)

    # ------------------------------------------------------- skills/todos/q
    def test_skill_tool(self):
        out = self.registry.execute("skill", {"id": "demo"})
        self.assertIn("Do the demo.", out)
        self.assertIn("not found", self.registry.execute("skill", {"id": "missing"}))

    def test_todowrite_and_question(self):
        out = self.registry.execute("todowrite", {"todos": [
            {"content": "plan", "status": "completed", "priority": "high"},
            {"content": "build"},
            {"content": "  "},
            "bad",
        ]}, emit=self.emit)
        self.assertIn("- [completed] plan (high)", out)
        self.assertIn("- [pending] build (medium)", out)
        self.assertEqual(len(self.registry.todos), 2)
        self.assertEqual(self.emitted[-1][0], "todos")
        self.assertEqual(len(self.emitted[-1][1]["todos"]), 2)
        self.assertIn("must be an array", self.registry.execute("todowrite", {"todos": "x"}))
        out = self.registry.execute("question", {"questions": [{"question": "Pick?", "options": [
            {"label": "A"}, {"label": "B"},
        ]}]}, emit=self.emit)
        self.assertIn("chat UI", out)
        self.assertEqual(self.emitted[-1][0], "question")

    def test_subagent_without_agent_context(self):
        out = self.registry.execute("subagent", {"description": "d", "prompt": "p"})
        self.assertIn("unavailable", out)
        out = self.registry.execute("task", {"description": "d", "prompt": "p"})
        self.assertIn("unavailable", out)

    def test_browser_and_railway_without_mcp(self):
        out = self.registry.execute("playwright_browser_click", {"element": "x"})
        self.assertIn("unavailable", out)
        out = self.registry.execute("railway-machine_ship", {})
        self.assertIn("unavailable", out)
        out = self.registry.execute("mcp__missing__tool", {})
        self.assertIn("unavailable", out)

    def test_experimental_image_generate(self):
        out = self.registry.execute("experimental_image_generate", {})
        self.assertIn("not configured", out)

    # ------------------------------------------------------------- code mode
    def test_execute_code_mode(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        out = self.registry.execute("execute", {"code": "return 1 + 2;"})
        self.assertEqual(out.strip(), "3")
        out = self.registry.execute("execute", {"code": (
            "const files = await tools.glob({pattern: '**/*.py'});\n"
            "console.log('found', files.split('\\n').length);\n"
            "const r = await tools.opencode.todowrite({todos: [{content: 'x'}]});\n"
            "return r.includes('Todo list updated');"
        )}, emit=self.emit)
        self.assertIn("found", out)
        self.assertIn("true", out)
        out = self.registry.execute("execute", {"code": "await tools.execute({code: 'return 1'});"})
        self.assertIn("CODE MODE ERROR", out)
        self.assertIn("recursive execute", out)
        out = self.registry.execute("execute", {"code": "throw new Error('boom');"})
        self.assertIn("CODE MODE ERROR", out)
        self.assertIn("boom", out)


class ShellAuthEnvTest(ToolsTest):
    def test_github_token_is_wired_into_shell_env(self):
        self.config["github"] = {"token": "ghp_secret", "login": "octocat"}
        env = self.registry._shell_env()
        self.assertEqual(env["GITHUB_TOKEN"], "ghp_secret")
        self.assertEqual(env["GH_TOKEN"], "ghp_secret")
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        count = int(env["GIT_CONFIG_COUNT"])
        keys = [env.get(f"GIT_CONFIG_KEY_{i}") for i in range(count)]
        self.assertIn("credential.helper", keys)

    def test_shell_uses_github_token(self):
        self.config["github"] = {"token": "ghp_secret", "login": "octocat"}
        out = self.registry.tool_shell({"command": "printf %s \"$GITHUB_TOKEN\""}, lambda *a: None)
        self.assertIn("ghp_secret", out)


if __name__ == "__main__":
    unittest.main()
