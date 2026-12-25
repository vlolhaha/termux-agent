import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from store import SessionStore


class SessionStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "session"
        self.store = SessionStore(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_get_list_delete(self):
        session = self.store.create("New chat", {"model": "m", "base_url": "u"})
        self.assertTrue((self.root / (session["id"] + ".json")).is_file())
        got = self.store.get(session["id"])
        self.assertEqual(got["id"], session["id"])
        self.assertEqual(got["model"], "m")
        self.assertEqual(got["totals"], {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
        listed = self.store.list()
        self.assertEqual([s["id"] for s in listed], [session["id"]])
        self.assertEqual(listed[0]["message_count"], 0)
        self.assertTrue(self.store.delete(session["id"]))
        self.assertFalse(self.store.delete(session["id"]))
        self.assertIsNone(self.store.get(session["id"]))

    def test_invalid_ids_rejected(self):
        for bad in ("../evil", "short", "a/b", "", "x" * 80):
            with self.assertRaises(ValueError):
                self.store.get(bad)

    def test_title_comes_from_first_user_message(self):
        session = self.store.create()
        self.store.append(session, {"role": "assistant", "content": "hello"})
        self.assertEqual(session["title"], "New chat")
        self.store.append(session, {"role": "user", "content": "  Fix   the\tbug  "})
        self.assertEqual(session["title"], "Fix the bug")
        long_text = "x" * 60
        session2 = self.store.create()
        self.store.append(session2, {"role": "user", "content": [{"type": "text", "text": long_text}]})
        self.assertTrue(session2["title"].endswith("…"))
        self.assertEqual(len(session2["title"]), 49)

    def test_subagent_sessions_hidden_from_list(self):
        main = self.store.create("Main")
        child = self.store.create("[explore] task")
        child["subagent"] = {"type": "explore", "description": "task"}
        child["parent_id"] = main["id"]
        self.store.save(child)
        ids = [s["id"] for s in self.store.list()]
        self.assertEqual(ids, [main["id"]])
        self.assertIsNotNone(self.store.get(child["id"]))

    def test_corrupt_and_foreign_files_ignored(self):
        (self.root / "broken.json").write_text("{not json", encoding="utf-8")
        (self.root / "note.json").write_text('{"hello": 1}', encoding="utf-8")
        self.assertEqual(self.store.list(), [])
        self.assertIsNone(self.store.get("broken"))

    def test_usage_and_activity_helpers(self):
        session = self.store.create()
        self.store.add_usage(session, {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7})
        self.store.add_usage(session, {"prompt_tokens": 1, "completion_tokens": "2", "total_tokens": 3})
        self.assertEqual(session["totals"], {"prompt_tokens": 4, "completion_tokens": 6, "total_tokens": 10})
        for i in range(600):
            self.store.append_activity(session, {"type": "tick", "text": str(i)})
        self.assertEqual(len(session["activity"]), 500)
        self.assertEqual(session["activity"][0]["text"], "100")
        self.assertIn("ts", session["activity"][0])

    def test_to_openai_messages(self):
        session = self.store.create()
        self.store.append(session, {
            "role": "user",
            "content": [{"type": "text", "text": "see this"}],
            "attachments": [
                {"name": "notes.txt", "inline": "hello"},
                {"name": "pic.png", "data_url": "data:image/png;base64,AAAA", "detail": "low"},
                {"name": "big.bin"},
            ],
        })
        self.store.append(session, {
            "role": "assistant",
            "content": "calling",
            "tool_calls": [{"id": "c1", "name": "read", "arguments": {"path": "a.txt"}}],
            "tool_results": [{"id": "c1", "content": "file body"}],
        })
        self.store.append(session, {"role": "assistant", "content": "final"})
        self.store.append(session, {"role": "system", "content": "extra system"})
        out = self.store.to_openai_messages(session)
        self.assertEqual(out[0]["role"], "user")
        parts = out[0]["content"]
        self.assertEqual(parts[0], {"type": "text", "text": "see this"})
        self.assertIn("hello", parts[1]["text"])
        self.assertEqual(parts[2]["type"], "image_url")
        self.assertEqual(parts[2]["image_url"]["url"], "data:image/png;base64,AAAA")
        self.assertEqual(parts[2]["image_url"]["detail"], "low")
        self.assertEqual(len(parts), 3)
        self.assertEqual(out[1]["role"], "assistant")
        self.assertEqual(out[1]["tool_calls"][0]["function"]["name"], "read")
        self.assertEqual(out[1]["tool_calls"][0]["function"]["arguments"], '{"path": "a.txt"}')
        self.assertEqual(out[2], {"role": "tool", "tool_call_id": "c1", "content": "file body"})
        self.assertEqual(out[3]["content"], "final")
        self.assertEqual(out[4]["role"], "system")

    def test_plain_user_text_becomes_string(self):
        session = self.store.create()
        self.store.append(session, {"role": "user", "content": "just text"})
        out = self.store.to_openai_messages(session)
        self.assertEqual(out, [{"role": "user", "content": "just text"}])


if __name__ == "__main__":
    unittest.main()
