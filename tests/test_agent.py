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

    def test_stream_once_emits_live_events(self):
        self.upstream.responder = lambda payload, index: final_events("hello", reasoning="planning")
        seen = []
        turn = self.agent.stream_once(
            [{"role": "user", "content": "hi"}], use_tools=False, emit=seen.append,
        )
        self.assertIn({"type": "reasoning", "delta": "planning"}, seen)
        self.assertTrue(any(e.get("type") == "token" for e in seen))
        self.assertEqual(turn["events"], seen)


def codex_text_events(text: str, usage: dict | None = None) -> list[dict]:
    return [
        {"type": "response.output_text.delta", "delta": text[:3]},
        {"type": "response.output_text.delta", "delta": text[3:]},
        {"type": "response.completed", "response": {
            "usage": usage or {"input_tokens": 11, "output_tokens": 4, "total_tokens": 15},
            "output": [{"type": "message", "role": "assistant",
                        "content": [{"type": "output_text", "text": text}]}],
        }},
    ]


def codex_tool_events(name: str, call_id: str, arguments: dict) -> list[dict]:
    raw = json.dumps(arguments)
    return [
        {"type": "response.output_item.added", "output_index": 0,
         "item": {"type": "function_call", "id": "fc_1", "call_id": call_id, "name": name, "arguments": ""}},
        {"type": "response.function_call_arguments.delta", "item_id": "fc_1", "delta": raw[:5]},
        {"type": "response.function_call_arguments.delta", "item_id": "fc_1", "delta": raw[5:]},
        {"type": "response.output_item.done", "output_index": 0,
         "item": {"type": "function_call", "id": "fc_1", "call_id": call_id, "name": name, "arguments": raw}},
        {"type": "response.completed", "response": {
            "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}, "output": [],
        }},
    ]


class CodexAgentTest(unittest.TestCase):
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
            "provider": "openai-codex",
            "base_url": f"http://127.0.0.1:{self.upstream.port}/backend-api/codex",
            "api_key": "codex-token",
            "oauth": {"provider": "openai-codex", "access_token": "codex-token", "refresh_token": "rt",
                      "expires_at": 9999999999, "account_id": "acct_1"},
            "model": "gpt-5.1-codex",
            "model_name": "Codex Agent",
            "temperature": 0.5,
            "max_tokens": 1024,
            "cwd": str(self.workspace),
            "system_prompt_extra": "",
            "include_usage": True,
            "reasoning_effort": "low",
        }
        self.store = SessionStore(self.app / "session")
        self.skills = SkillManager(self.app)
        self.plugins = PluginManager(self.app, {"config": self.config})
        self.mcp = MCPManager(self.app)
        self.registry = ToolRegistry(self.app, self.workspace, self.mcp, self.skills, self.plugins, self.config)
        self.agent = Agent(self.config, self.store, self.registry)
        self.registry.agent = self.agent

    def tearDown(self):
        self.upstream.close()
        self.tmp.cleanup()

    def _responder(self, payload, index):
        if any(item.get("type") == "function_call_output" for item in payload.get("input", [])):
            return codex_text_events("All done!", {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15})
        return codex_tool_events("todowrite", "call_x", {
            "todos": [{"content": "step one", "status": "pending", "priority": "high"}],
        })

    def test_full_tool_loop_over_responses_api(self):
        self.upstream.responder = self._responder
        session = self.store.create()
        events = list(self.agent.run(session, "do the task"))
        types = [e["type"] for e in events]
        self.assertIn("token", types)
        self.assertIn("tool_start", types)
        self.assertIn("tool_end", types)
        self.assertEqual(types[-1], "status")
        done = [e for e in events if e["type"] == "done"][0]
        self.assertEqual(done["message"]["content"], "All done!")

        self.assertEqual(len(self.upstream.requests), 2)
        first = self.upstream.requests[0]
        self.assertTrue(first["stream"])
        self.assertFalse(first["store"])
        self.assertIn("instructions", first)
        self.assertIn("Codex Agent", first["instructions"])
        self.assertIn(str(self.workspace), first["instructions"])
        self.assertEqual(first["reasoning"]["effort"], "low")
        self.assertTrue(first["tools"])
        self.assertEqual(first["tools"][0]["type"], "function")
        self.assertIn("name", first["tools"][0])
        self.assertNotIn("function", first["tools"][0])
        self.assertEqual(first["input"][0]["role"], "user")
        headers = self.upstream.headers_log[0]
        self.assertEqual(headers.get("chatgpt-account-id"), "acct_1")
        self.assertEqual(headers.get("originator"), "codex_cli_rs")
        self.assertEqual(headers.get("authorization"), "Bearer codex-token")

        second = self.upstream.requests[1]
        outputs = [item for item in second["input"] if item.get("type") == "function_call_output"]
        self.assertEqual(len(outputs), 1)
        self.assertEqual(outputs[0]["call_id"], "call_x")
        self.assertIn("Todo list updated", outputs[0]["output"])
        calls = [item for item in second["input"] if item.get("type") == "function_call"]
        self.assertEqual(calls[0]["name"], "todowrite")

        stored = self.store.get(session["id"])
        self.assertEqual(stored["totals"], {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30})
        self.assertEqual(stored["messages"][1]["tool_calls"][0]["name"], "todowrite")
        self.assertTrue(stored["messages"][1]["tool_results"][0]["content"].startswith("Todo list updated"))

    def test_codex_stream_events_arrive_before_completion(self):
        self.upstream.event_delay = 0.12
        self.upstream.responder = lambda payload, index: codex_text_events("hello")
        import time as _time
        seen_at = []
        for kind, payload in self.agent._stream_turn([{"role": "user", "content": "hi"}]):
            if kind == "event":
                seen_at.append(_time.time())
        self.assertEqual(len(seen_at), 2)
        self.assertGreater(seen_at[-1] - seen_at[0], 0.05)

    def test_codex_input_conversion(self):
        messages = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": [{"type": "text", "text": "look"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}}]},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "read", "arguments": "{\"path\":\"a\"}"}}]},
            {"role": "tool", "tool_call_id": "c1", "content": "file body"},
            {"role": "assistant", "content": "answer"},
        ]
        instructions, items = Agent._codex_input(messages)
        self.assertEqual(instructions, "sys")
        self.assertEqual([i["type"] for i in items], ["message", "function_call", "function_call_output", "message"])
        self.assertEqual(items[0]["content"][1], {"type": "input_image", "image_url": "data:image/png;base64,AA"})
        self.assertEqual(items[1]["call_id"], "c1")
        self.assertEqual(items[2]["output"], "file body")
        self.assertEqual(items[3]["content"][0]["type"], "output_text")


if __name__ == "__main__":
    unittest.main()
