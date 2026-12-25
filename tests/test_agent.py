import json
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent import Agent, ThinkRouter, normalize_base_url
from mcp import MCPManager
from mock_upstream import MockUpstream, final_events
from plugins import PluginManager
from skills import SkillManager
from store import SessionStore
from tools import ToolRegistry


class ThinkRouterTest(unittest.TestCase):
    def test_split_think_tags(self):
        router = ThinkRouter()
        self.assertEqual(router.feed("<thi"), ("", ""))
        self.assertEqual(router.feed("nk>a</th"), ("", "a"))
        self.assertEqual(router.feed("ink>b"), ("b", ""))
        self.assertEqual(router.flush(), ("", ""))

    def test_inline_and_multiple_tags(self):
        router = ThinkRouter()
        content, thought = router.feed("<think>abc</think>hi <thinking>two</thinking>!")
        self.assertEqual(content, "hi !")
        self.assertEqual(thought, "abctwo")

    def test_unclosed_tag_streams_as_reasoning(self):
        router = ThinkRouter()
        self.assertEqual(router.feed("<thinking>abc"), ("", "abc"))
        self.assertEqual(router.flush(), ("", ""))

    def test_plain_text_is_not_swallowed(self):
        router = ThinkRouter()
        content, thought = router.feed("hello <")
        self.assertEqual((content, thought), ("hello ", ""))
        content, thought = router.feed("world")
        self.assertEqual((content, thought), ("<world", ""))
        self.assertEqual(router.flush(), ("", ""))


class BaseUrlTest(unittest.TestCase):
    def test_normalize(self):
        cases = {
            "https://api.openai.com/v1": "https://api.openai.com/v1",
            "https://api.openai.com/v1/": "https://api.openai.com/v1",
            "https://api.openai.com": "https://api.openai.com/v1",
            "https://x.test/openai": "https://x.test/openai/v1",
            "https://x.test/v1/chat/completions": "https://x.test/v1",
            "https://x.test/chat/completions": "https://x.test/v1",
            "": "",
            None: "",
        }
        for raw, expected in cases.items():
            self.assertEqual(normalize_base_url(raw), expected, raw)


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = Path(self.tmp.name) / "app"
        self.workspace = Path(self.tmp.name) / "work"
        self.app.mkdir()
        self.workspace.mkdir()
        shutil.copytree(ROOT / "assets", self.app / "assets")
        shutil.copytree(ROOT / "skills", self.app / "skills")
        (self.app / "mcp.json").write_text('{"mcpServers": {}}', encoding="utf-8")
        (self.app / "plugins").mkdir()
        self.upstream = MockUpstream()
        self.config = {
            "base_url": self.upstream.base_url,
            "api_key": "sk-test",
            "model": "mock-model",
            "model_name": "Mock Agent",
            "temperature": 0.5,
            "max_tokens": 1024,
            "cwd": str(self.workspace),
            "system_prompt_extra": "",
            "include_usage": True,
        }
        self.store = SessionStore(self.app / "session")
        self.skills = SkillManager(self.app)
        self.plugins = PluginManager(self.app, {"config": self.config})
        self.mcp = MCPManager(self.app)
        self.registry = ToolRegistry(
            self.app, self.workspace, self.mcp, self.skills, self.plugins, self.config,
        )
        self.agent = Agent(self.config, self.store, self.registry)
        self.registry.agent = self.agent

    def tearDown(self):
        self.upstream.close()
        self.tmp.cleanup()

    def test_system_prompt_and_messages(self):
        prompt = self.agent.system_prompt()
        self.assertNotIn("{{", prompt)
        self.assertIn("mock-model", prompt)
        self.assertIn("Mock Agent", prompt)
        self.assertIn(str(self.workspace), prompt)
        self.assertIn("Available skills", prompt)
        session = self.store.create()
        self.store.append(session, {"role": "system", "content": "old system"})
        self.store.append(session, {"role": "user", "content": "hi"})
        messages = self.agent.build_messages(session)
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertNotIn("old system", messages[0]["content"])

    def test_legacy_messages_sanitises(self):
        messages = [
            {"role": "system", "content": "sys"},
            {"role": "assistant", "content": "calling", "tool_calls": [{"id": "c"}]},
            {"role": "tool", "tool_call_id": "c", "content": "r"},
            {"role": "user", "content": [{"type": "text", "text": "a"}, {"type": "weird"}, {"type": "image_url", "image_url": {"url": "data:x"}}]},
            {"role": "assistant", "content": [{"type": "text", "text": "hello"}]},
        ]
        out = self.agent._legacy_messages(messages)
        self.assertEqual(out[0], {"role": "system", "content": "sys"})
        self.assertEqual(out[1], {"role": "assistant", "content": "calling"})
        self.assertEqual(out[2]["role"], "user")
        self.assertEqual(len(out[2]["content"]), 2)
        self.assertEqual(out[3], {"role": "assistant", "content": "hello"})
        self.assertFalse(any(m.get("role") == "tool" for m in out))
        self.assertFalse(any("tool_calls" in m for m in out))
        many = [{"role": "user", "content": str(i)} for i in range(40)]
        self.assertEqual(len(self.agent._legacy_messages(many)), 24)

    def test_legacy_messages_keeps_valid_tool_pairs(self):
        messages = [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "read", "arguments": "{}"}},
                {"id": "c2", "type": "function", "function": {"name": "write", "arguments": "{}"}},
            ]},
            {"role": "tool", "tool_call_id": "c1", "content": "ok"},
            {"role": "tool", "tool_call_id": "ghost", "content": "orphan"},
            {"role": "assistant", "content": "done"},
        ]
        out = self.agent._legacy_messages(messages)
        self.assertEqual([m["role"] for m in out], ["user", "assistant", "tool", "assistant"])
        self.assertEqual([c["id"] for c in out[1]["tool_calls"]], ["c1"])
        self.assertEqual(out[2], {"role": "tool", "tool_call_id": "c1", "content": "ok"})
        self.assertEqual(out[3]["content"], "done")

    def test_full_tool_loop(self):
        session = self.store.create()
        events = list(self.agent.run(session, "do the task"))
        types = [e["type"] for e in events]
        self.assertIn("reasoning", types)
        self.assertIn("tool_start", types)
        self.assertIn("tool_end", types)
        self.assertEqual(types[-1], "status")
        self.assertIn("usage", types)
        self.assertIn("done", types)

        starts = [e for e in events if e["type"] == "tool_start"]
        self.assertEqual(starts[0]["name"], "todowrite")
        ends = [e for e in events if e["type"] == "tool_end"]
        self.assertFalse(ends[0]["error"])
        self.assertIn("Todo list updated", ends[0]["result"])

        done = [e for e in events if e["type"] == "done"][0]
        self.assertEqual(done["message"]["content"], "All done!")

        self.assertEqual(len(self.upstream.requests), 2)
        second = self.upstream.requests[1]
        tool_msgs = [m for m in second["messages"] if m.get("role") == "tool"]
        self.assertEqual(len(tool_msgs), 1)
        self.assertIn("Todo list updated", tool_msgs[0]["content"])
        self.assertIn("tools", second)

        stored = self.store.get(session["id"])
        self.assertEqual(len(stored["messages"]), 3)
        self.assertEqual(stored["messages"][0]["role"], "user")
        call_msg = stored["messages"][1]
        self.assertEqual(call_msg["tool_calls"][0]["name"], "todowrite")
        self.assertEqual(call_msg["tool_calls"][0]["status"], "ok")
        self.assertTrue(call_msg["tool_results"][0]["content"].startswith("Todo list updated"))
        self.assertEqual(stored["totals"], {"prompt_tokens": 30, "completion_tokens": 12, "total_tokens": 42})
        self.assertGreater(len(stored["activity"]), 0)

    def test_legacy_repair_after_400(self):
        self.upstream.fail_first = 3
        session = self.store.create()
        events = list(self.agent.run(session, "hello"))
        self.assertTrue(session.get("legacy_repair"))
        self.assertTrue(any(
            e.get("type") == "status" and "tương thích" in e.get("text", "") for e in events
        ))
        self.assertIn("done", [e["type"] for e in events])
        last_request = self.upstream.requests[3]
        self.assertFalse(any(m.get("role") == "tool" for m in last_request["messages"]))
        self.assertFalse(any("tool_calls" in m for m in last_request["messages"]))

    def test_http_error_body_is_reported_once(self):
        self.upstream.status_override = (401, "invalid api key")
        with self.assertRaises(RuntimeError) as ctx:
            self.agent.stream_once([{"role": "user", "content": "x"}], use_tools=False)
        message = str(ctx.exception)
        self.assertIn("HTTP 401", message)
        self.assertIn("invalid api key", message)

    def test_run_reports_error_and_still_finishes(self):
        self.upstream.status_override = (401, "invalid api key")
        session = self.store.create()
        events = list(self.agent.run(session, "hello"))
        errors = [e for e in events if e["type"] == "error"]
        self.assertEqual(len(errors), 1)
        self.assertIn("invalid api key", errors[0]["message"])
        done = [e for e in events if e["type"] == "done"][0]
        self.assertIn("Lỗi", done["message"]["content"])
        stored = self.store.get(session["id"])
        self.assertEqual(stored["messages"][-1]["role"], "assistant")
        self.assertTrue(any(a.get("type") == "error" for a in stored["activity"]))

    def test_cancel_before_start(self):
        cancel = threading.Event()
        cancel.set()
        session = self.store.create()
        events = list(self.agent.run(session, "hello", cancel=cancel))
        self.assertEqual([e["type"] for e in events], ["status", "status"])
        self.assertEqual(events[-1]["text"], "Đã dừng")
        self.assertEqual(self.upstream.requests, [])
        stored = self.store.get(session["id"])
        self.assertEqual(len(stored["messages"]), 1)
        self.assertEqual(stored["messages"][0]["role"], "user")

    def test_subagent_run_and_persistence(self):
        def responder(payload, index):
            text = json.dumps(payload.get("messages", []), ensure_ascii=False)
            if "Subagent task:" in text:
                return final_events("child report")
            return final_events("parent report")
        self.upstream.responder = responder

        main = self.store.create("Main")
        emit_events = []

        def emit(kind, data):
            emit_events.append((kind, data))
        emit.cancel = None
        emit.session = main
        text, child_id = self.agent._run_subagent(
            description="explore repo", prompt="find files", agent_type="explore", emit=emit,
        )
        self.assertEqual(text, "child report")
        child = self.store.get(child_id)
        self.assertEqual(child["subagent"]["type"], "explore")
        self.assertEqual(child["parent_id"], main["id"])
        self.assertEqual([s["id"] for s in self.store.list()], [main["id"]])
        system_prompt = self.upstream.requests[0]["messages"][0]["content"]
        self.assertIn("explore", system_prompt)
        self.assertIn("read-only", system_prompt)
        self.assertIn("Subagent task: explore repo", system_prompt)

    def test_subagent_general_excludes_recursion(self):
        def responder(payload, index):
            return final_events("done")
        self.upstream.responder = responder
        text = self.agent.run_subagent("general", "do it", agent_type="general")
        self.assertEqual(text, "done")
        child = self.store.list()
        self.assertEqual(child, [])


if __name__ == "__main__":
    unittest.main()
