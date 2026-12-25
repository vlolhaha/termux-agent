import base64
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import server
from mock_upstream import MockUpstream


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = Path(self.tmp.name) / "app"
        self.work = Path(self.tmp.name) / "work"
        self.app.mkdir()
        self.work.mkdir()
        shutil.copytree(ROOT / "assets", self.app / "assets")
        shutil.copytree(ROOT / "web", self.app / "web")
        shutil.copytree(ROOT / "skills", self.app / "skills")
        (self.app / "plugins").mkdir()
        (self.app / "mcp.json").write_text('{"mcpServers": {}}', encoding="utf-8")
        self.upstream = MockUpstream()

        self.old_state = getattr(server.Handler, "state", None)
        self.old_log = server.Handler.log_message
        server.Handler.log_message = lambda *args, **kwargs: None
        server.Handler.state = server.AppState(self.app)
        self.state = server.Handler.state
        self.state.save_config({"cwd": str(self.work)})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.upstream.close()
        for client in self.state.mcp.clients.values():
            client.stop()
        server.Handler.log_message = self.old_log
        if self.old_state is not None:
            server.Handler.state = self.old_state
        self.tmp.cleanup()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def request(self, method: str, path: str, body=None, raw: bool = False):
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.url(path), data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                content = resp.read()
                status = resp.status
                ctype = resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            content = exc.read()
            status = exc.code
            ctype = exc.headers.get("Content-Type", "")
        if raw:
            return status, content, ctype
        return status, json.loads(content.decode("utf-8")), ctype

    def configure(self):
        status, data, _ = self.request("POST", "/api/config", {"config": {
            "base_url": self.upstream.base_url,
            "api_key": "sk-test",
            "model": "mock-model",
            "model_name": "Mock Agent",
            "temperature": 0.4,
            "max_tokens": 2048,
            "cwd": str(self.work),
        }})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertTrue(data["config"]["has_api_key"])
        return data["config"]

    def parse_sse(self, body: str):
        events = []
        for chunk in body.replace("\r\n", "\n").split("\n\n"):
            if not chunk.strip():
                continue
            name = "message"
            data_text = ""
            for line in chunk.split("\n"):
                if line.startswith("event:"):
                    name = line[6:].strip()
                elif line.startswith("data:"):
                    data_text += line[5:].strip()
            if data_text:
                payload = json.loads(data_text)
                events.append((name, payload))
        return events

    # ------------------------------------------------------------------ tests
    def test_static_and_integrations(self):
        status, body, ctype = self.request("GET", "/", raw=True)
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"Termux Agent", body)
        status, body, ctype = self.request("GET", "/app.js", raw=True)
        self.assertEqual(status, 200)
        self.assertIn(b"renderMarkdown", body)
        status, data, _ = self.request("GET", "/api/tools")
        self.assertEqual(data["count"], 45)
        status, data, _ = self.request("GET", "/api/skills")
        self.assertIn("web-research", [s["name"] for s in data["skills"]])
        status, data, _ = self.request("GET", "/api/plugins")
        self.assertEqual(data["plugins"], [])
        status, data, _ = self.request("GET", "/api/mcp")
        self.assertEqual(data["servers"], [])
        status, data, _ = self.request("GET", "/api/commands")
        ids = [c["id"] for c in data["commands"]]
        self.assertIn("/new", ids)
        self.assertIn("/todo", ids)
        self.assertIn("/web-research", ids)
        status, data, _ = self.request("POST", "/api/reload", {})
        self.assertTrue(data["ok"])
        status, data, _ = self.request("GET", "/api/does-not-exist")
        self.assertEqual(status, 404)
        status, body, _ = self.request("GET", "/nope.html", raw=True)
        self.assertEqual(status, 404)
        status, body, _ = self.request("GET", "/api/file?path=../../server.py", raw=True)
        self.assertEqual(status, 404)

    def test_config_models_and_connection_test(self):
        cfg = self.configure()
        self.assertEqual(cfg["model"], "mock-model")
        status, data, _ = self.request("GET", "/api/config")
        self.assertEqual(data["config"]["model"], "mock-model")
        self.assertTrue(data["config"]["has_api_key"])
        status, data, _ = self.request("GET", "/api/models")
        self.assertEqual(data["models"], ["mock-model"])
        status, data, _ = self.request("POST", "/api/test", {"config": {
            "base_url": self.upstream.base_url, "api_key": "sk-test", "model": "mock-model",
        }})
        self.assertTrue(data["ok"])
        self.assertEqual(data["reply"], "ok")
        status, data, _ = self.request("POST", "/api/test", {"config": {
            "base_url": "", "api_key": "", "model": "",
        }})
        self.assertEqual(status, 400)

    def test_session_upload_chat_and_delete(self):
        self.configure()
        status, data, _ = self.request("POST", "/api/session/new", {"title": "New chat"})
        sid = data["session"]["id"]
        self.assertTrue(sid)

        # Upload a text file and a tiny PNG.
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        status, up, _ = self.request("POST", "/api/upload", {"session_id": sid, "files": [
            {"name": "note.txt", "type": "text/plain", "data": base64.b64encode(b"hello upload").decode()},
            {"name": "pic.png", "type": "image/png", "data": base64.b64encode(png).decode()},
        ]})
        self.assertTrue(up["ok"])
        files = {f["name"]: f for f in up["files"]}
        self.assertEqual(files["note.txt"]["inline"], "hello upload")
        self.assertTrue(files["pic.png"]["data_url"].startswith("data:image/png;base64,"))
        status, body, _ = self.request("GET", files["note.txt"]["url"], raw=True)
        self.assertEqual(status, 200)
        self.assertEqual(body, b"hello upload")
        self.assertTrue((self.app / "upload" / sid / "note.txt").is_file())
        self.assertTrue(files["note.txt"]["path"].startswith("upload/"))

        # Chat: mock upstream calls todowrite, then answers.
        status, body, ctype = self.request("POST", "/api/chat", {"session_id": sid, "text": "run it"}, raw=True)
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", ctype)
        events = self.parse_sse(body.decode("utf-8"))
        names = [name for name, _ in events]
        self.assertIn("tool_start", names)
        self.assertIn("tool_end", names)
        self.assertIn("usage", names)
        self.assertIn("done", names)
        done = [payload for name, payload in events if name == "done"][0]
        self.assertEqual(done["message"]["content"], "All done!")

        status, data, _ = self.request("GET", f"/api/session/{sid}")
        session = data["session"]
        self.assertEqual(len(session["messages"]), 3)
        self.assertEqual(session["totals"], {"prompt_tokens": 30, "completion_tokens": 12, "total_tokens": 42})
        status, data, _ = self.request("GET", "/api/sessions")
        self.assertIn(sid, [s["id"] for s in data["sessions"]])

        # Stop with no active run.
        status, data, _ = self.request("POST", "/api/stop", {"session_id": sid})
        self.assertTrue(data["ok"])
        self.assertFalse(data["stopped"])

        # Validation errors.
        status, data, _ = self.request("POST", "/api/chat", {"session_id": sid, "text": "  "})
        self.assertEqual(status, 400)
        status, data, _ = self.request("POST", "/api/chat", {"session_id": "missingid", "text": "x"})
        self.assertEqual(status, 404)

        # Delete session.
        status, data, _ = self.request("DELETE", f"/api/session/{sid}")
        self.assertTrue(data["ok"])
        status, data, _ = self.request("GET", f"/api/session/{sid}")
        self.assertEqual(status, 404)
        status, data, _ = self.request("DELETE", f"/api/session/{sid}")
        self.assertEqual(status, 404)

    def test_chat_streams_error_when_upstream_rejects(self):
        self.configure()
        self.upstream.status_override = (401, "invalid api key")
        status, data, _ = self.request("POST", "/api/session/new", {})
        sid = data["session"]["id"]
        status, body, _ = self.request("POST", "/api/chat", {"session_id": sid, "text": "hi"}, raw=True)
        events = self.parse_sse(body.decode("utf-8"))
        errors = [payload for name, payload in events if name == "error"]
        self.assertEqual(len(errors), 1)
        self.assertIn("invalid api key", errors[0]["message"])
        self.assertIn("done", [name for name, _ in events])

    def test_connect_providers_and_github_token(self):
        from unittest import mock
        status, data, _ = self.request("GET", "/api/connect/providers")
        self.assertEqual(status, 200)
        self.assertEqual([p["id"] for p in data["providers"]],
                         ["openai-codex", "openai", "github-copilot", "gemini", "github"])
        with mock.patch("providers.verify_github_token", return_value={"token": "ghp_test", "login": "octocat"}):
            status, data, _ = self.request("POST", "/api/connect/apikey",
                                           {"provider": "github", "api_key": "ghp_test"})
        self.assertEqual(status, 200)
        self.assertTrue(data["config"]["github_connected"])
        self.assertEqual(data["config"]["github_login"], "octocat")
        self.assertNotIn("github", data["config"])
        self.assertNotIn("ghp_test", json.dumps(data))
        saved = json.loads((self.app / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["github"], {"token": "ghp_test", "login": "octocat"})
        status, data, _ = self.request("GET", "/api/connect/providers")
        github = [p for p in data["providers"] if p["id"] == "github"][0]
        self.assertTrue(github["connected"])
        status, data, _ = self.request("POST", "/api/connect/disconnect", {"provider": "github"})
        self.assertFalse(data["config"]["github_connected"])
        saved = json.loads((self.app / "config.json").read_text(encoding="utf-8"))
        self.assertNotIn("github", saved)

    def test_connect_gemini_apikey(self):
        from unittest import mock
        with mock.patch("providers.list_models", return_value=["gemini-2.5-pro", "gemini-2.5-flash"]):
            status, data, _ = self.request("POST", "/api/connect/apikey",
                                           {"provider": "gemini", "api_key": "g-key"})
        self.assertEqual(status, 200)
        config = data["config"]
        self.assertEqual(config["provider"], "gemini")
        self.assertEqual(config["base_url"], "https://generativelanguage.googleapis.com/v1beta/openai")
        self.assertEqual(config["model"], "gemini-2.5-flash")
        self.assertTrue(config["has_api_key"])

    def test_connect_device_flow(self):
        import time
        from unittest import mock
        flow = {"provider": "openai-codex", "user_code": "AB-12", "device_code": "d1",
                "verification_uri": "https://auth.openai.com/codex/device", "interval": 1, "expires_in": 900}
        creds = {"provider": "openai-codex", "access_token": "at", "refresh_token": "rt",
                 "expires_at": 9999999999, "account_id": "acct_1"}
        with mock.patch("providers.start_device", return_value=dict(flow)), \
             mock.patch("providers.poll_device", return_value=("ok", creds)), \
             mock.patch("providers.list_models", return_value=["gpt-5.1-codex", "gpt-5"]):
            status, data, _ = self.request("POST", "/api/connect/device", {"provider": "openai-codex"})
            self.assertEqual(status, 200)
            self.assertEqual(data["user_code"], "AB-12")
            self.assertNotIn("device_code", data)
            state = {"status": "pending"}
            for _ in range(50):
                status, state, _ = self.request("GET", "/api/connect/status?provider=openai-codex")
                if state["status"] != "pending":
                    break
                time.sleep(0.1)
            self.assertEqual(state["status"], "ok")
        saved = json.loads((self.app / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["provider"], "openai-codex")
        self.assertEqual(saved["model"], "gpt-5.1-codex")
        self.assertEqual(saved["base_url"], "https://chatgpt.com/backend-api/codex")
        self.assertEqual(saved["oauth"]["account_id"], "acct_1")
        self.assertTrue(saved["api_key"])

    def test_commands_include_connect(self):
        status, data, _ = self.request("GET", "/api/commands")
        ids = [c["id"] for c in data["commands"]]
        self.assertIn("/connect", ids)

    def test_cancel_active_generation(self):
        # A slow upstream lets us stop mid-request.
        def slow(payload, index):
            import time
            time.sleep(1.5)
            from mock_upstream import final_events
            return final_events("too late")
        self.upstream.responder = slow
        self.configure()
        status, data, _ = self.request("POST", "/api/session/new", {})
        sid = data["session"]["id"]

        result = {}

        def run_chat():
            req = urllib.request.Request(
                self.url("/api/chat"),
                data=json.dumps({"session_id": sid, "text": "hi"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    result["body"] = resp.read().decode("utf-8", "replace")
            except Exception as exc:  # pragma: no cover
                result["error"] = str(exc)

        thread = threading.Thread(target=run_chat)
        thread.start()
        import time
        time.sleep(0.4)
        status, data, _ = self.request("POST", "/api/stop", {"session_id": sid})
        self.assertTrue(data["ok"])
        self.assertTrue(data["stopped"])
        thread.join(timeout=10)
        self.assertFalse(thread.is_alive())
        status, data, _ = self.request("GET", f"/api/session/{sid}")
        self.assertTrue(any(a.get("type") == "status" and "dừng" in a.get("text", "")
                            for a in data["session"]["activity"]))
        self.assertEqual(data["session"]["messages"][-1]["role"], "user")


if __name__ == "__main__":
    unittest.main()
