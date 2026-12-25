"""Tiny OpenAI-compatible mock server used by the test suite.

It streams SSE chat completions from a pluggable responder so the agent loop
can be tested without network access or a real API key.
"""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def thinking_events(text: str) -> list[dict]:
    return [{"choices": [{"delta": {"reasoning_content": text}}]}]


def token_events(text: str) -> list[dict]:
    return [{"choices": [{"delta": {"content": text}}]}]


def tool_call_events(name: str, call_id: str, arguments: dict) -> list[dict]:
    raw = json.dumps(arguments)
    half = len(raw) // 2
    return [
        {"choices": [{"delta": {"tool_calls": [{
            "index": 0, "id": call_id, "type": "function",
            "function": {"name": name, "arguments": raw[:half]},
        }]}}]},
        {"choices": [{"delta": {"tool_calls": [{
            "index": 0, "function": {"arguments": raw[half:]},
        }]}}]},
        {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]},
        {"usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}},
    ]


def final_events(text: str, reasoning: str = "", usage: dict | None = None) -> list[dict]:
    events = []
    if reasoning:
        events.extend(thinking_events(reasoning))
    events.extend(token_events(text))
    events.append({"choices": [{"delta": {}, "finish_reason": "stop"}]})
    events.append({"usage": usage or {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})
    return events


class MockUpstream:
    def __init__(self):
        self.requests: list[dict] = []
        self.headers_log: list[dict] = []
        self.fail_first = 0
        self.status_override: tuple[int, str] | None = None
        self.event_delay = 0.0
        self.responder = self._default_responder
        self._lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _send_json(self, code: int, obj: dict) -> None:
                body = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path.endswith("/models"):
                    return self._send_json(200, {"data": [{"id": "mock-model"}]})
                self._send_json(404, {"error": {"message": "not found"}})

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                with outer._lock:
                    outer.requests.append(payload)
                    outer.headers_log.append({k.lower(): v for k, v in self.headers.items()})
                    if outer.fail_first > 0:
                        outer.fail_first -= 1
                        return self._send_json(400, {"error": {"message": "legacy payload rejected"}})
                    override = outer.status_override
                    responder = outer.responder
                    index = len(outer.requests) - 1
                if override:
                    code, message = override
                    return self._send_json(code, {"error": {"message": message}})
                if self.path.endswith("/responses"):
                    # Responses API streaming (Codex backend).
                    events = responder(payload, index)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Connection", "close")
                    self.close_connection = True
                    self.end_headers()
                    for event in events:
                        kind = event.get("type", "message")
                        chunk = f"event: {kind}\ndata: {json.dumps(event)}\n\n".encode("utf-8")
                        self.wfile.write(chunk)
                        self.wfile.flush()
                        if outer.event_delay:
                            time.sleep(outer.event_delay)
                    return
                if not payload.get("stream", False):
                    return self._send_json(200, {
                        "choices": [{"message": {"role": "assistant", "content": "ok"}}],
                        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                    })
                events = responder(payload, index)
                data = "".join("data: " + json.dumps(event) + "\n\n" for event in events)
                data += "data: [DONE]\n\n"
                raw = data.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Connection", "close")
                self.close_connection = True
                self.end_headers()
                self.wfile.write(raw)
                self.wfile.flush()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"

    def _default_responder(self, payload: dict, index: int) -> list[dict]:
        messages = payload.get("messages", [])
        if any(m.get("role") == "tool" for m in messages):
            return final_events(
                "All done!",
                reasoning="finishing",
                usage={"prompt_tokens": 20, "completion_tokens": 7, "total_tokens": 27},
            )
        return [
            *thinking_events("planning"),
            *tool_call_events("todowrite", "call_1", {
                "todos": [{"content": "step one", "status": "pending", "priority": "high"}],
            }),
        ]

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
