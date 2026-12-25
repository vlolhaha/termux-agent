import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp import MCPClient, MCPManager


FAKE_SERVER = r'''
import json
import sys

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except ValueError:
        continue
    method = msg.get("method")
    mid = msg.get("id")
    if method == "notifications/initialized":
        # Notifications have no id and must not be answered.
        continue
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {},
                  "serverInfo": {"name": "fake", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [{"name": "echo", "description": "Echo text",
                             "inputSchema": {"type": "object",
                                             "properties": {"text": {"type": "string"}}}}]}
    elif method == "tools/call":
        args = (msg.get("params") or {}).get("arguments") or {}
        if args.get("fail"):
            result = {"isError": True, "content": [{"type": "text", "text": "bad call"}]}
        else:
            result = {"content": [{"type": "text", "text": "ECHO:" + str(args.get("text", ""))}]}
    else:
        result = {}
    if mid is not None:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
        sys.stdout.flush()
'''


class MCPTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.script = self.root / "fake_mcp.py"
        self.script.write_text(FAKE_SERVER, encoding="utf-8")
        self.manager = None

    def tearDown(self):
        if self.manager:
            for client in self.manager.clients.values():
                client.stop()
        self.tmp.cleanup()

    def test_stdio_client_does_not_wait_for_notification_reply(self):
        client = MCPClient("fake", {"command": sys.executable, "args": [str(self.script)]})
        started = time.time()
        client.start(timeout=5.0)
        elapsed = time.time() - started
        self.assertIsNone(client.error)
        self.assertLess(elapsed, 4.0, "startup must not wait for notifications/initialized")
        self.assertEqual([t["name"] for t in client.tools], ["echo"])
        self.assertEqual(client.call_tool("echo", {"text": "hi"}), "ECHO:hi")
        self.assertEqual(client.call_tool("echo", {"text": "", "fail": True}),
                         "MCP ERROR: \nbad call")
        status = client.status()
        self.assertEqual(status["name"], "fake")
        self.assertEqual(status["mode"], "stdio")
        self.assertEqual(status["tools"], ["echo"])
        self.assertIsNone(status["error"])
        client.stop()

    def test_manager_loads_config_and_routes_calls(self):
        (self.root / "mcp.json").write_text(json.dumps({"mcpServers": {
            "fake": {"command": sys.executable, "args": [str(self.script)]},
            "disabled": {"command": sys.executable, "args": [str(self.script)], "disabled": True},
            "broken": {"command": "definitely-not-a-real-binary-xyz"},
        }}), encoding="utf-8")
        self.manager = MCPManager(self.root)
        tools = self.manager.tools()
        names = [t["function"]["name"] for t in tools]
        self.assertEqual(names, ["mcp__fake__echo"])
        self.assertEqual(tools[0]["function"]["parameters"]["properties"]["text"]["type"], "string")
        client = self.manager.find("mcp__fake__echo")
        self.assertIsNotNone(client)
        self.assertEqual(client.name, "fake")
        self.assertEqual(self.manager.call(client, "mcp__fake__echo", {"text": "yo"}), "ECHO:yo")
        self.assertIsNone(self.manager.find("playwright_browser_click"))
        self.assertIsNone(self.manager.find("mcp__unknown__x"))
        status = {s["name"]: s for s in self.manager.status()}
        self.assertEqual(set(status), {"fake", "broken"})
        self.assertIsNone(status["fake"]["error"])
        self.assertIsNotNone(status["broken"]["error"])

    def test_open_code_config_shape(self):
        (self.root / "mcp.json").write_text(json.dumps({"mcp": {"servers": {
            "fake": {"command": sys.executable, "args": [str(self.script)]},
        }}}), encoding="utf-8")
        self.manager = MCPManager(self.root)
        names = [t["function"]["name"] for t in self.manager.tools()]
        self.assertEqual(names, ["mcp__fake__echo"])

    def test_invalid_config_is_ignored(self):
        (self.root / "mcp.json").write_text("{not json", encoding="utf-8")
        self.manager = MCPManager(self.root)
        self.assertEqual(self.manager.tools(), [])
        self.assertEqual(self.manager.status(), [])


if __name__ == "__main__":
    unittest.main()
