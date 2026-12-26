#!/usr/bin/env python3
"""Termux Agent - a ChatGPT-style web UI for any OpenAI-compatible API.

Pure Python standard library. No pip installs, no litellm, no databases.

    python3 server.py --port 8080
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import secrets
import sys
import uuid
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

import providers
from agent import Agent, normalize_base_url
from mcp import MCPManager
from plugins import PluginManager
from skills import SkillManager
from store import SessionStore
from tools import ToolRegistry


APP_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG: Dict[str, Any] = {
    "base_url": os.environ.get("AI_BASE_URL", ""),
    "api_key": os.environ.get("AI_API_KEY", os.environ.get("OPENAI_API_KEY", "")),
    "model": os.environ.get("AI_MODEL", ""),
    "model_name": os.environ.get("AI_MODEL_NAME", "Assistant"),
    "temperature": 0.7,
    "max_tokens": 8192,
    "cwd": str(APP_DIR),
    "system_prompt_extra": "",
    "include_usage": True,
    "theme": "light",
    "ui_lang": "vi",
    "reply_language": "auto",
    "background": "",
    "provider": "custom",
    "oauth": {},
    "reasoning_effort": "medium",
    "endpoints": [],
    "active_endpoint": "",
}

THINKING_LEVELS = ("minimal", "low", "medium", "high", "xhigh")


def _slug(value: str, fallback: str = "endpoint") -> str:
    text = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(value or "").strip().lower()).strip("-")
    return (text or fallback)[:48]


def _rules_dir(app_dir: Path) -> Path:
    path = app_dir / "rules"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _background_dir(app_dir: Path) -> Path:
    path = app_dir / "background"
    path.mkdir(parents=True, exist_ok=True)
    return path


class AppState:
    def __init__(self, app_dir: Path):
        self.app_dir = app_dir
        self.config_path = app_dir / "config.json"
        self.config = self._load_config()
        self._ensure_endpoints()
        self.store = SessionStore(app_dir / "session")
        self.mcp = MCPManager(app_dir)
        self.skills = SkillManager(app_dir)
        self.plugins = PluginManager(app_dir, {"app_dir": str(app_dir), "config": self.config})
        self.registry = ToolRegistry(
            app_dir, self.config.get("cwd") or app_dir, self.mcp,
            self.skills, self.plugins, self.config,
        )
        self.agent = Agent(self.config, self.store, self.registry)
        self.registry.agent = self.agent
        self.agent.on_config_change = self.persist_config
        self._cancel_lock = threading.Lock()
        self._cancels: Dict[str, threading.Event] = {}
        self._connect_lock = threading.Lock()
        self._flows: Dict[str, Dict[str, Any]] = {}

    def begin_cancel(self, sid: str) -> threading.Event:
        event = threading.Event()
        with self._cancel_lock:
            self._cancels[sid] = event
        return event

    def request_cancel(self, sid: str) -> bool:
        with self._cancel_lock:
            event = self._cancels.get(sid)
        if not event:
            # Subagents run under their own cancel event.
            return self.agent.cancel_subagent(sid)
        event.set()
        # Unblock a stream that is waiting for the next LLM token.
        response = getattr(event, "response", None)
        if response is not None:
            try:
                response.close()
            except Exception:
                pass
        return True

    def end_cancel(self, sid: str, event: threading.Event) -> None:
        with self._cancel_lock:
            if self._cancels.get(sid) is event:
                self._cancels.pop(sid, None)

    def _load_config(self) -> Dict[str, Any]:
        config = dict(DEFAULT_CONFIG)
        if self.config_path.is_file():
            try:
                data = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    config.update(data)
            except (ValueError, OSError):
                pass
        return config

    def save_config(self, incoming: Dict[str, Any]) -> Dict[str, Any]:
        allowed = list(DEFAULT_CONFIG.keys()) + ["headers"]
        touched_active = [k for k in ("provider", "base_url", "api_key", "oauth", "model") if k in incoming]
        for key in allowed:
            if key in incoming:
                self.config[key] = incoming[key]
        if "reasoning_effort" in incoming:
            effort = str(self.config.get("reasoning_effort") or "").lower()
            self.config["reasoning_effort"] = effort if effort in THINKING_LEVELS else "medium"
        # Tool-call loops are unlimited now; drop the legacy setting.
        self.config.pop("max_iterations", None)
        self.config["cwd"] = str(self.config.get("cwd") or self.app_dir)
        self.registry.workspace = str(Path(self.config["cwd"]).resolve())
        self._ensure_endpoints()
        ep = self._active_endpoint()
        if ep is not None and touched_active and "endpoints" not in incoming:
            for key in touched_active:
                ep[key] = self.config.get(key)
        elif ep is not None and "endpoints" in incoming:
            self._sync_from_endpoint()
        self.persist_config()
        return self.config

    # ----------------------------------------------------------- endpoints
    def _ensure_endpoints(self) -> None:
        eps = self.config.get("endpoints")
        eps = [e for e in eps if isinstance(e, dict) and e.get("id")] if isinstance(eps, list) else []
        if not eps and (self.config.get("base_url") or self.config.get("api_key")):
            provider_id = str(self.config.get("provider") or "custom")
            info = providers.PROVIDERS_BY_ID.get(provider_id) or {}
            eps.append({
                "id": _slug(provider_id, "default"),
                "name": info.get("name") or "Custom",
                "provider": provider_id,
                "base_url": str(self.config.get("base_url") or ""),
                "api_key": str(self.config.get("api_key") or ""),
                "oauth": self.config.get("oauth") if isinstance(self.config.get("oauth"), dict) else {},
                "model": str(self.config.get("model") or ""),
            })
            self.config["active_endpoint"] = eps[0]["id"]
        self.config["endpoints"] = eps
        active = str(self.config.get("active_endpoint") or "")
        if not any(str(e.get("id")) == active for e in eps):
            self.config["active_endpoint"] = str(eps[0]["id"]) if eps else ""

    def _active_endpoint(self) -> Optional[Dict[str, Any]]:
        active = str(self.config.get("active_endpoint") or "")
        for ep in self.config.get("endpoints") or []:
            if isinstance(ep, dict) and str(ep.get("id")) == active:
                return ep
        return None

    def _sync_from_endpoint(self) -> None:
        ep = self._active_endpoint()
        if ep is None:
            return
        self.config["provider"] = str(ep.get("provider") or "custom")
        self.config["base_url"] = str(ep.get("base_url") or "")
        self.config["api_key"] = str(ep.get("api_key") or "")
        self.config["oauth"] = dict(ep.get("oauth") or {}) if isinstance(ep.get("oauth"), dict) else {}
        model = str(ep.get("model") or "")
        if model:
            self.config["model"] = model

    def _upsert_endpoint(self, data: Dict[str, Any], make_active: bool = True) -> Dict[str, Any]:
        eps = self.config.setdefault("endpoints", [])
        ep_id = _slug(str(data.get("id") or data.get("name") or "endpoint"))
        existing = next((e for e in eps if isinstance(e, dict) and str(e.get("id")) == ep_id), None)
        base = dict(existing or {})
        for key in ("name", "provider", "base_url", "api_key", "oauth", "model"):
            if key in data:
                base[key] = data[key]
        base["id"] = ep_id
        base.setdefault("provider", "custom")
        base.setdefault("name", base.get("provider") or "Custom")
        base.setdefault("base_url", "")
        base.setdefault("api_key", "")
        base.setdefault("oauth", {})
        base.setdefault("model", "")
        if existing is None:
            eps.append(base)
        else:
            existing.clear()
            existing.update(base)
        if make_active or not self.config.get("active_endpoint"):
            self.config["active_endpoint"] = ep_id
            self._sync_from_endpoint()
        self.persist_config()
        return base

    def public_endpoints(self) -> list:
        active = str(self.config.get("active_endpoint") or "")
        out = []
        for ep in self.config.get("endpoints") or []:
            if not isinstance(ep, dict):
                continue
            info = providers.PROVIDERS_BY_ID.get(str(ep.get("provider") or "")) or {}
            row = {k: ep.get(k) for k in ("id", "name", "provider", "base_url", "model")}
            row["has_api_key"] = bool(ep.get("api_key"))
            row["connected"] = bool(ep.get("api_key")) or bool(ep.get("oauth"))
            row["kind"] = "oauth" if isinstance(ep.get("oauth"), dict) and ep["oauth"] else "apikey"
            row["provider_name"] = info.get("name") or ep.get("name") or "Custom"
            row["active"] = str(ep.get("id")) == active
            out.append(row)
        return out

    def select_endpoint(self, endpoint_id: str) -> None:
        ep = next((e for e in self.config.get("endpoints") or []
                   if isinstance(e, dict) and str(e.get("id")) == endpoint_id), None)
        if ep is None:
            raise providers.ProviderError("Endpoint không tồn tại.")
        self.config["active_endpoint"] = endpoint_id
        self._sync_from_endpoint()
        self.persist_config()

    def delete_endpoint(self, endpoint_id: str) -> None:
        eps = [e for e in (self.config.get("endpoints") or [])
               if not (isinstance(e, dict) and str(e.get("id")) == endpoint_id)]
        self.config["endpoints"] = eps
        self._ensure_endpoints()
        self._sync_from_endpoint()
        self.persist_config()

    def persist_config(self) -> None:
        try:
            self.config_path.write_text(
                json.dumps(self.config, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass

    def public_config(self) -> Dict[str, Any]:
        cfg = dict(self.config)
        github = self.config.get("github") if isinstance(self.config.get("github"), dict) else {}
        cfg.pop("github", None)
        cfg["github_connected"] = bool(github.get("token"))
        cfg["github_login"] = str(github.get("login") or "")
        cfg["has_api_key"] = bool(cfg.get("api_key"))
        cfg["endpoints"] = self.public_endpoints()
        cfg["active_endpoint"] = str(self.config.get("active_endpoint") or "")
        return cfg

    # ---------------------------------------------------- provider connections
    def connect_providers(self) -> list:
        github = self.config.get("github") if isinstance(self.config.get("github"), dict) else {}
        connected = {str(ep.get("provider")) for ep in (self.config.get("endpoints") or [])
                     if isinstance(ep, dict) and (ep.get("api_key") or ep.get("oauth"))}
        out = []
        for item in providers.PROVIDERS:
            row = dict(item)
            if item["id"] == "openai-codex":
                row["methods"] = ["pkce", "device"]
            if item["id"] == "github":
                row["connected"] = bool(github.get("token"))
                row["account"] = str(github.get("login") or "")
            else:
                row["connected"] = item["id"] in connected
            out.append(row)
        return out

    @staticmethod
    def public_flow(flow: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider": flow.get("provider"),
            "status": flow.get("status"),
            "user_code": flow.get("user_code"),
            "verification_uri": flow.get("verification_uri"),
            "interval": flow.get("interval"),
            "expires_at": flow.get("expires_at"),
            "error": flow.get("error"),
            "url": flow.get("url"),
            "mode": flow.get("mode"),
        }

    def start_connect(self, provider_id: str) -> Dict[str, Any]:
        provider = providers.PROVIDERS_BY_ID.get(provider_id)
        if not provider or provider.get("auth") != "device":
            raise providers.ProviderError("Provider không hỗ trợ đăng nhập bằng mã thiết bị.")
        flow = providers.start_device(provider_id)
        flow["status"] = "pending"
        flow["started_at"] = time.time()
        flow["expires_at"] = time.time() + float(flow.get("expires_in") or 900)
        with self._connect_lock:
            self._flows[provider_id] = flow
        threading.Thread(target=self._poll_connect, args=(flow,), daemon=True).start()
        return self.public_flow(flow)

    def start_connect_pkce(self, provider_id: str) -> Dict[str, Any]:
        """OpenAI ChatGPT browser login with the full Codex scope set."""
        if provider_id != "openai-codex":
            raise providers.ProviderError("Provider này không hỗ trợ đăng nhập bằng trình duyệt.")
        info = providers.start_codex_pkce()
        flow: Dict[str, Any] = {
            "provider": provider_id,
            "status": "pending",
            "mode": "pkce",
            "url": info["url"],
            "state": info["state"],
            "verifier": info["verifier"],
            "redirect_uri": info["redirect_uri"],
            "started_at": time.time(),
            "expires_at": time.time() + 600,
        }
        with self._connect_lock:
            self._flows[provider_id] = flow
        threading.Thread(target=self._pkce_callback_listener, args=(flow,), daemon=True).start()
        return self.public_flow(flow)

    def connect_code(self, provider_id: str, raw_input: str) -> Dict[str, Any]:
        """Finish the PKCE flow from a pasted callback URL or raw code."""
        with self._connect_lock:
            flow = self._flows.get(provider_id)
        if not flow or flow.get("mode") != "pkce":
            raise providers.ProviderError("Chưa có phiên đăng nhập bằng trình duyệt. Hãy bắt đầu lại.")
        text = str(raw_input or "").strip()
        code = text
        state = ""
        if "code=" in text:
            query = urllib.parse.urlparse(text).query or text.split("?", 1)[-1]
            params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
            code = params.get("code") or ""
            state = params.get("state") or ""
            if params.get("error"):
                raise providers.ProviderError("OpenAI từ chối đăng nhập: " + (params.get("error_description") or params["error"]))
        if state and flow.get("state") and state != flow.get("state"):
            raise providers.ProviderError("State không khớp. Hãy bắt đầu đăng nhập lại.")
        if not code:
            raise providers.ProviderError("Không tìm thấy mã uỷ quyền trong nội dung bạn dán.")
        creds = providers.exchange_codex_code(code, str(flow.get("verifier") or ""))
        self._apply_connection(provider_id, credentials=creds)
        flow["status"] = "ok"
        flow.pop("verifier", None)
        return self.public_flow(flow)

    def _pkce_callback_listener(self, flow: Dict[str, Any]) -> None:
        from http.server import BaseHTTPRequestHandler, HTTPServer

        app = self

        class Callback(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                pass

            def _page(self, message: str, ok: bool) -> None:
                color = "#2f8f5b" if ok else "#c45555"
                html = ("<!doctype html><meta charset='utf-8'><title>OpenAI login</title>"
                        "<body style='font-family:system-ui;padding:40px;text-align:center'>"
                        f"<h2 style='color:{color}'>{message}</h2>"
                        "<p>Bạn có thể đóng tab này và quay lại ứng dụng.</p></body>").encode("utf-8")
                self.send_response(200 if ok else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

            def do_GET(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/auth/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                if flow.get("status") != "pending":
                    return self._page("Phiên đăng nhập này đã được xử lý.", True)
                params = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
                if params.get("error"):
                    flow["status"] = "error"
                    flow["error"] = params.get("error_description") or params["error"]
                    return self._page("Đăng nhập thất bại: " + str(flow["error"]), False)
                if params.get("state") and params.get("state") != flow.get("state"):
                    flow["status"] = "error"
                    flow["error"] = "State không khớp."
                    return self._page("Đăng nhập thất bại: state không khớp.", False)
                try:
                    app.connect_code("openai-codex", str(params.get("code") or ""))
                except Exception as exc:
                    flow["status"] = "error"
                    flow["error"] = str(exc)
                    return self._page("Đăng nhập thất bại: " + str(exc), False)
                return self._page("Đăng nhập thành công!", True)

        try:
            server = HTTPServer(("127.0.0.1", 1455), Callback)
        except OSError:
            # Port 1455 is busy: the user can still paste the callback URL.
            return
        try:
            deadline = float(flow.get("expires_at") or (time.time() + 600))
            while flow.get("status") == "pending" and time.time() < deadline:
                server.timeout = 0.5
                server.handle_request()
        finally:
            server.server_close()

    def _poll_connect(self, flow: Dict[str, Any]) -> None:
        provider_id = str(flow.get("provider"))
        interval = max(1, int(flow.get("interval") or 5))
        while True:
            time.sleep(interval)
            if flow.get("status") != "pending":
                return
            if time.time() > float(flow.get("expires_at") or 0):
                flow["status"] = "expired"
                flow["error"] = "Mã đăng nhập đã hết hạn. Hãy thử lại."
                return
            try:
                status, payload = providers.poll_device(provider_id, str(flow.get("device_code")), str(flow.get("user_code")))
            except providers.ProviderError as exc:
                flow["status"] = "error"
                flow["error"] = str(exc)
                return
            except Exception as exc:
                flow["status"] = "error"
                flow["error"] = f"Lỗi đăng nhập: {exc}"
                return
            if status == "pending":
                continue
            if status != "ok":
                flow["status"] = "error"
                flow["error"] = str(payload or "Đăng nhập thất bại")
                return
            try:
                self._apply_connection(provider_id, credentials=payload)
            except Exception as exc:
                flow["status"] = "error"
                flow["error"] = str(exc)
                return
            flow["status"] = "ok"
            flow.pop("device_code", None)
            return

    def _apply_connection(self, provider_id: str, credentials: Optional[Dict[str, Any]] = None,
                          api_key: Optional[str] = None, model: Optional[str] = None,
                          strict: bool = False) -> None:
        temp: Dict[str, Any] = {"provider": provider_id, "base_url": "", "api_key": "",
                                "model": "", "oauth": {}}
        providers.apply_provider(temp, provider_id, credentials=credentials,
                                 api_key=api_key, model=model, strict=strict)
        info = providers.PROVIDERS_BY_ID.get(provider_id) or {}
        self._upsert_endpoint({
            "id": provider_id,
            "name": info.get("name") or provider_id,
            "provider": provider_id,
            "base_url": temp.get("base_url") or "",
            "api_key": temp.get("api_key") or "",
            "oauth": temp.get("oauth") or {},
            "model": temp.get("model") or "",
        }, make_active=True)
        self.config["cwd"] = str(self.config.get("cwd") or self.app_dir)
        self.registry.workspace = str(Path(self.config["cwd"]).resolve())
        self.persist_config()

    def connect_apikey(self, provider_id: str, api_key: str, model: Optional[str] = None) -> Dict[str, Any]:
        provider = providers.PROVIDERS_BY_ID.get(provider_id)
        if not provider or provider.get("auth") not in ("apikey", "token"):
            raise providers.ProviderError("Provider này không dùng API key hoặc token.")
        if provider_id == "github":
            # GitHub token is for git/gh tooling; it does not change the chat model.
            self.config["github"] = providers.verify_github_token(api_key)
            self.persist_config()
            return self.public_config()
        if not str(api_key or "").strip():
            raise providers.ProviderError("Hãy nhập API key.")
        self._apply_connection(provider_id, api_key=str(api_key).strip(), model=model, strict=True)
        return self.public_config()

    def disconnect_provider(self, provider_id: str) -> None:
        if provider_id == "github":
            if self.config.pop("github", None) is not None:
                self.persist_config()
            return
        self.delete_endpoint(provider_id)
        if str(self.config.get("provider") or "custom") == provider_id:
            self.config["provider"] = "custom"
            self.config["oauth"] = {}
            self.config["base_url"] = ""
            self.config["api_key"] = ""
            self.config["model"] = ""
            self.persist_config()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TermuxAgent/1.0"
    state: AppState

    # ------------------------------------------------------------------ utils
    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, ctype: str, extra: Optional[Dict[str, str]] = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _json(self, obj: Any, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _error(self, message: str, status: int = 400) -> None:
        self._json({"error": message, "ok": False}, status)

    def _read_json(self) -> Dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _query(self) -> Dict[str, str]:
        parsed = urllib.parse.urlparse(self.path)
        return {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}

    def _route(self) -> str:
        return urllib.parse.urlparse(self.path).path

    # ------------------------------------------------------------------- GET
    def do_GET(self) -> None:
        route = self._route()
        try:
            if route in ("/", "/index.html", "/agent.html"):
                # Keep the chat UI in its own file: other agents on this VM may
                # overwrite web/index.html for unrelated projects.
                return self._static("agent.html")
            if route.startswith("/api/"):
                return self._api_get(route)
            return self._static(route.lstrip("/"))
        except Exception as exc:
            traceback.print_exc()
            self._error(f"Server error: {exc}", 500)

    def _api_get(self, route: str) -> None:
        state = self.state
        if route == "/api/config":
            return self._json({"ok": True, "config": state.public_config()})
        if route == "/api/sessions":
            return self._json({"ok": True, "sessions": state.store.list()})
        if route.startswith("/api/session/"):
            sid = route.rsplit("/", 1)[-1]
            session = state.store.get(sid)
            if not session:
                return self._error("Session not found", 404)
            return self._json({"ok": True, "session": session})
        if route == "/api/subagents":
            sid = self._query().get("session_id", "")
            subs = state.store.list_subagents(sid) if sid else []
            running = getattr(state.agent, "_subagent_cancels", {})
            for sub in subs:
                if sub.get("id") in running:
                    sub["status"] = "running"
            return self._json({"ok": True, "subagents": subs})
        if route == "/api/tools":
            tools = state.registry.definitions()
            return self._json({
                "ok": True,
                "count": len(tools),
                "tools": [{"name": t.get("function", {}).get("name"),
                           "description": (t.get("function", {}).get("description") or "")[:200]}
                          for t in tools],
            })
        if route == "/api/skills":
            return self._json({"ok": True, "skills": state.skills.list()})
        if route.startswith("/api/skills/"):
            name = urllib.parse.unquote(route[len("/api/skills/"):])
            skill = state.skills.get(name)
            if not skill:
                return self._error("Skill not found", 404)
            return self._json({"ok": True, "skill": {
                "id": skill["id"], "name": skill["name"], "description": skill["description"],
                "content": skill["content"], "source": skill["source"],
            }})
        if route == "/api/endpoints":
            return self._json({"ok": True, "endpoints": state.public_endpoints(),
                               "active": state.config.get("active_endpoint") or ""})
        if route == "/api/languages":
            return self._json({"ok": True, "languages": self._languages()})
        if route == "/api/rules":
            return self._json({"ok": True, "rules": self._rules_list()})
        if route == "/api/backgrounds":
            names = sorted(p.name for p in _background_dir(state.app_dir).iterdir()
                           if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"))
            return self._json({"ok": True, "backgrounds": names})
        if route == "/api/background":
            return self._serve_background(self._query().get("file", ""))
        if route == "/api/stats":
            sid = self._query().get("session_id", "")
            current: Dict[str, Any] = {}
            if sid and re.match(r"^[A-Za-z0-9_-]{6,64}$", sid):
                session = state.store.get(sid)
                if session:
                    current = self._usage_view(session.get("totals") or {})
                    current["sessions"] = 1
                    current["messages"] = len(session.get("messages") or [])
            all_view = self._usage_view(state.store.stats())
            stored = state.store.stats()
            all_view["sessions"] = stored["sessions"]
            all_view["messages"] = stored["messages"]
            return self._json({"ok": True, "all": all_view, "current": current})
        if route == "/api/export":
            return self._export_sessions(self._query().get("session", ""))
        if route == "/api/plugins":
            return self._json({"ok": True, "plugins": state.plugins.list()})
        if route == "/api/mcp":
            return self._json({"ok": True, "servers": state.mcp.status()})
        if route == "/api/commands":
            commands = [
                {"id": "/new", "label": "New chat", "description": "Tạo session mới"},
                {"id": "/clear", "label": "Clear chat", "description": "Xoá nội dung session hiện tại"},
                {"id": "/connect", "label": "Connect provider", "description": "Đăng nhập OpenAI (ChatGPT), GitHub Copilot, Gemini"},
                {"id": "/settings", "label": "Settings", "description": "Base URL, API key, model"},
                {"id": "/models", "label": "Models", "description": "Chọn model theo provider (có tìm kiếm)"},
                {"id": "/thinking", "label": "Thinking level", "description": "Chỉnh mức suy nghĩ: minimal, low, medium, high, xhigh"},
                {"id": "/stats", "label": "Token stats", "description": "Thống kê token: cache, input, output, tổng"},
                {"id": "/tools", "label": "Tools", "description": "Xem tool / skill / plugin / MCP"},
                {"id": "/usage", "label": "Token usage", "description": "Hiện số token đã dùng"},
                {"id": "/todo", "label": "Todo list", "description": "Xem danh sách todo của phiên"},
                {"id": "/help", "label": "Help", "description": "Hướng dẫn dùng"},
            ]
            for skill in state.skills.list():
                commands.append({"id": "/" + skill["name"], "label": skill["name"],
                                 "description": "Skill: " + (skill.get("description") or "")[:80]})
            return self._json({"ok": True, "commands": commands})
        if route == "/api/connect/providers":
            return self._json({"ok": True, "providers": state.connect_providers(),
                               "current": state.config.get("provider") or "custom"})
        if route == "/api/connect/status":
            provider_id = self._query().get("provider", "")
            with state._connect_lock:
                flow = dict(state._flows.get(provider_id) or {})
            if not flow:
                return self._json({"ok": True, "provider": provider_id, "status": "idle"})
            payload = state.public_flow(flow)
            payload["ok"] = True
            return self._json(payload)
        if route == "/api/models":
            return self._proxy_models()
        if route == "/api/file":
            return self._serve_upload(self._query().get("path", ""))
        return self._error("Not found", 404)

    def _static(self, name: str) -> None:
        root = (self.state.app_dir / "web").resolve()
        candidate = (root / name).resolve()
        if root not in candidate.parents and candidate != root:
            return self._error("Forbidden", 403)
        if name in ("", "."):
            candidate = root / "agent.html"
        if not candidate.is_file():
            return self._error("Not found", 404)
        ctype = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or "javascript" in ctype or "json" in ctype:
            ctype += "; charset=utf-8"
        self._send(200, candidate.read_bytes(), ctype)

    @staticmethod
    def _usage_view(totals: Dict[str, Any]) -> Dict[str, int]:
        prompt = int(totals.get("prompt_tokens", 0) or 0)
        completion = int(totals.get("completion_tokens", 0) or 0)
        total = int(totals.get("total_tokens", 0) or 0) or (prompt + completion)
        return {
            "input": prompt,
            "output": completion,
            "total": total,
            "cache": int(totals.get("cached_tokens", 0) or 0),
            "cache_write": int(totals.get("cache_write_tokens", 0) or 0),
        }

    @staticmethod
    def _languages() -> list:
        path = APP_DIR / "assets" / "languages.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _rules_list(self) -> list:
        workspace = Path(str(self.state.config.get("cwd") or self.state.app_dir)).resolve()
        out = []
        agents = workspace / "AGENTS.md"
        if agents.is_file():
            try:
                out.append({"name": "AGENTS.md", "scope": "workspace", "path": str(agents),
                            "content": agents.read_text(encoding="utf-8")})
            except OSError:
                pass
        for path in sorted(_rules_dir(self.state.app_dir).glob("*.md")):
            try:
                out.append({"name": path.name, "scope": "rules", "path": str(path),
                            "content": path.read_text(encoding="utf-8")})
            except OSError:
                pass
        return out

    def _serve_background(self, name: str) -> None:
        safe = os.path.basename(name)
        if not safe or safe != name:
            return self._error("Not found", 404)
        root = _background_dir(self.state.app_dir).resolve()
        candidate = (root / safe).resolve()
        if root not in candidate.parents or not candidate.is_file():
            return self._error("Not found", 404)
        ctype = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self._send(200, candidate.read_bytes(), ctype)

    def _export_sessions(self, sid: str = "") -> None:
        store = self.state.store
        sessions = []
        if sid:
            if not re.match(r"^[A-Za-z0-9_-]{6,64}$", sid):
                return self._error("Invalid session id")
            session = store.get(sid)
            if not session:
                return self._error("Session not found", 404)
            sessions = [session]
        else:
            for row in store.list(limit=10000):
                session = store.get(str(row["id"]))
                if session:
                    sessions.append(session)
        payload = json.dumps({"app": "termux-agent", "version": 1,
                              "exported_at": time.time(), "sessions": sessions},
                             ensure_ascii=False, indent=2).encode("utf-8")
        filename = f"chat-{sid or 'all'}.json"
        self._send(200, payload, "application/json; charset=utf-8",
                   {"Content-Disposition": f'attachment; filename="{filename}"'})

    def _serve_upload(self, rel: str) -> None:
        root = (self.state.app_dir / "upload").resolve()
        candidate = (root / rel).resolve()
        if root not in candidate.parents or not candidate.is_file():
            return self._error("File not found", 404)
        ctype = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self._send(200, candidate.read_bytes(), ctype)

    def _proxy_models(self) -> None:
        query = self._query()
        if query.get("all"):
            state = self.state
            out = []
            active = str(state.config.get("active_endpoint") or "")
            for ep in state.config.get("endpoints") or []:
                if not isinstance(ep, dict):
                    continue
                cfg = dict(state.config)
                for key in ("provider", "base_url", "api_key", "oauth"):
                    cfg[key] = ep.get(key)
                cfg["provider"] = str(ep.get("provider") or "custom")
                cfg["base_url"] = str(ep.get("base_url") or "")
                cfg["api_key"] = str(ep.get("api_key") or "")
                cfg["oauth"] = ep.get("oauth") if isinstance(ep.get("oauth"), dict) else {}
                cfg["_persist_hook"] = state.persist_config
                info = providers.PROVIDERS_BY_ID.get(str(ep.get("provider") or "")) or {}
                row: Dict[str, Any] = {
                    "id": ep.get("id"), "name": info.get("name") or ep.get("name") or "Custom",
                    "provider": ep.get("provider") or "custom", "base_url": ep.get("base_url") or "",
                    "active": str(ep.get("id")) == active, "model": ep.get("model") or "",
                    "models": [], "error": "",
                }
                try:
                    row["models"] = providers.list_models(cfg)
                except Exception as exc:
                    row["error"] = str(exc)
                out.append(row)
            return self._json({"ok": True, "groups": out})
        try:
            endpoint_id = query.get("endpoint", "")
            cfg = self.state.config
            if endpoint_id:
                ep = next((e for e in (cfg.get("endpoints") or [])
                           if isinstance(e, dict) and str(e.get("id")) == endpoint_id), None)
                if ep is None:
                    return self._error("Endpoint không tồn tại.", 404)
                cfg = dict(cfg)
                for key in ("provider", "base_url", "api_key", "oauth"):
                    cfg[key] = ep.get(key)
                cfg["provider"] = str(ep.get("provider") or "custom")
                cfg["base_url"] = str(ep.get("base_url") or "")
                cfg["api_key"] = str(ep.get("api_key") or "")
                cfg["oauth"] = ep.get("oauth") if isinstance(ep.get("oauth"), dict) else {}
                cfg["_persist_hook"] = self.state.persist_config
            ids = providers.list_models(cfg)
            self._json({"ok": True, "models": ids})
        except Exception as exc:
            self._error(f"Không lấy được danh sách model: {exc}", 502)

    # ------------------------------------------------------------------ POST
    def do_POST(self) -> None:
        route = self._route()
        try:
            if route == "/api/config":
                return self._post_config()
            if route == "/api/connect/device":
                return self._connect_device()
            if route == "/api/connect/apikey":
                return self._connect_apikey()
            if route == "/api/connect/disconnect":
                return self._connect_disconnect()
            if route == "/api/connect/pkce":
                return self._connect_pkce()
            if route == "/api/connect/code":
                return self._connect_code()
            if route == "/api/endpoints":
                return self._save_endpoint()
            if route == "/api/endpoints/select":
                return self._select_endpoint()
            if route == "/api/model":
                return self._set_model()
            if route == "/api/thinking":
                return self._set_thinking()
            if route == "/api/rules":
                return self._save_rule()
            if route == "/api/skills":
                return self._save_skill()
            if route == "/api/mcp":
                return self._save_mcp()
            if route == "/api/background":
                return self._save_background()
            if route == "/api/import":
                return self._import_sessions()
            if route == "/api/session/new":
                return self._new_session()
            if route == "/api/upload":
                return self._upload()
            if route == "/api/test":
                return self._test_connection()
            if route == "/api/reload":
                self.state.skills.reload()
                self.state.plugins.reload()
                self.state.mcp.reload()
                return self._json({"ok": True})
            if route == "/api/stop":
                return self._stop()
            if route == "/api/chat":
                return self._chat()
            return self._error("Not found", 404)
        except Exception as exc:
            traceback.print_exc()
            self._error(f"Server error: {exc}", 500)

    def _post_config(self) -> None:
        incoming = self._read_json()
        config = self.state.save_config(incoming.get("config", incoming))
        self._json({"ok": True, "config": self.state.public_config()})

    def _connect_device(self) -> None:
        body = self._read_json()
        provider_id = str(body.get("provider") or "")
        try:
            flow = self.state.start_connect(provider_id)
        except providers.ProviderError as exc:
            return self._error(str(exc), 400)
        payload = dict(flow)
        payload["ok"] = True
        self._json(payload)

    def _connect_apikey(self) -> None:
        body = self._read_json()
        provider_id = str(body.get("provider") or "")
        try:
            config = self.state.connect_apikey(provider_id, str(body.get("api_key") or ""),
                                               body.get("model") or None)
        except providers.ProviderError as exc:
            return self._error(str(exc), 400)
        self._json({"ok": True, "config": config})

    def _connect_disconnect(self) -> None:
        body = self._read_json()
        provider_id = str(body.get("provider") or "")
        self.state.disconnect_provider(provider_id)
        self._json({"ok": True, "config": self.state.public_config()})

    def _connect_pkce(self) -> None:
        body = self._read_json()
        provider_id = str(body.get("provider") or "openai-codex")
        try:
            flow = self.state.start_connect_pkce(provider_id)
        except providers.ProviderError as exc:
            return self._error(str(exc), 400)
        payload = dict(flow)
        payload["ok"] = True
        self._json(payload)

    def _connect_code(self) -> None:
        body = self._read_json()
        provider_id = str(body.get("provider") or "openai-codex")
        try:
            flow = self.state.connect_code(provider_id, str(body.get("input") or body.get("code") or ""))
        except providers.ProviderError as exc:
            return self._error(str(exc), 400)
        payload = dict(flow)
        payload["ok"] = True
        payload["config"] = self.state.public_config()
        self._json(payload)

    def _save_endpoint(self) -> None:
        body = self._read_json()
        data = body.get("endpoint") if isinstance(body.get("endpoint"), dict) else body
        if not str(data.get("name") or data.get("base_url") or data.get("id") or "").strip():
            return self._error("Hãy nhập tên hoặc base URL.")
        provider = str(data.get("provider") or "custom")
        if provider == "openai-codex":
            data = {**data, "base_url": data.get("base_url") or providers.CODEX_BASE}
        elif provider == "github-copilot":
            data = {**data, "base_url": data.get("base_url") or providers.COPILOT_BASE}
        elif provider == "openai" and not data.get("base_url"):
            data = {**data, "base_url": providers.OPENAI_BASE}
        elif provider == "gemini" and not data.get("base_url"):
            data = {**data, "base_url": providers.GEMINI_BASE}
        make_active = bool(body.get("select", True))
        ep = self.state._upsert_endpoint(data, make_active=make_active)
        self._json({"ok": True, "endpoint": ep, "config": self.state.public_config()})

    def _select_endpoint(self) -> None:
        body = self._read_json()
        try:
            self.state.select_endpoint(str(body.get("id") or ""))
        except providers.ProviderError as exc:
            return self._error(str(exc), 404)
        self._json({"ok": True, "config": self.state.public_config()})

    def _set_model(self) -> None:
        body = self._read_json()
        model = str(body.get("model") or "").strip()
        if not model:
            return self._error("Thiếu model")
        endpoint_id = str(body.get("endpoint_id") or "")
        eps = self.state.config.get("endpoints") or []
        if endpoint_id:
            ep = next((e for e in eps if isinstance(e, dict) and str(e.get("id")) == endpoint_id), None)
            if ep is None:
                return self._error("Endpoint không tồn tại.", 404)
            self.state.config["active_endpoint"] = endpoint_id
            self.state._sync_from_endpoint()
            ep["model"] = model
        else:
            ep = self.state._active_endpoint()
            if ep is not None:
                ep["model"] = model
        self.state.config["model"] = model
        effort = str(body.get("reasoning_effort") or "").strip().lower()
        if effort in THINKING_LEVELS:
            self.state.config["reasoning_effort"] = effort
        self.state.persist_config()
        self._json({"ok": True, "config": self.state.public_config()})

    def _set_thinking(self) -> None:
        body = self._read_json()
        effort = str(body.get("effort") or "").strip().lower()
        if effort not in THINKING_LEVELS:
            return self._error("Mức suy nghĩ không hợp lệ.")
        self.state.config["reasoning_effort"] = effort
        self.state.persist_config()
        self._json({"ok": True, "reasoning_effort": effort, "config": self.state.public_config()})

    def _save_rule(self) -> None:
        body = self._read_json()
        scope = str(body.get("scope") or "rules")
        name = os.path.basename(str(body.get("name") or "AGENTS.md").strip()) or "AGENTS.md"
        if not name.lower().endswith(".md"):
            name += ".md"
        if scope == "workspace":
            workspace = Path(str(self.state.config.get("cwd") or self.state.app_dir)).resolve()
            path = workspace / "AGENTS.md"
        else:
            scope = "rules"
            if not re.match(r"^[\w.\- ()]{1,80}\.md$", name):
                return self._error("Tên file không hợp lệ.")
            path = _rules_dir(self.state.app_dir) / name
        if body.get("delete"):
            if path.is_file():
                path.unlink()
            return self._json({"ok": True, "rules": self._rules_list()})
        try:
            path.write_text(str(body.get("content") or ""), encoding="utf-8")
        except OSError as exc:
            return self._error(f"Không ghi được file: {exc}", 500)
        self._json({"ok": True, "rules": self._rules_list()})

    def _save_skill(self) -> None:
        body = self._read_json()
        name = str(body.get("name") or "").strip()
        if body.get("delete"):
            skill = self.state.skills.get(name)
            if not skill:
                return self._error("Skill not found", 404)
            path = Path(skill["path"])
            root = self.state.skills.root.resolve()
            resolved = path.resolve()
            if root in resolved.parents and resolved.is_file():
                resolved.unlink()
            self.state.skills.reload()
            return self._json({"ok": True, "skills": self.state.skills.list()})
        if not re.match(r"^[\w.\- ]{1,64}$", name):
            return self._error("Tên skill chỉ gồm chữ, số, khoảng trắng, - _ .")
        description = str(body.get("description") or "").strip()
        content = str(body.get("content") or "").strip()
        if not content:
            return self._error("Nội dung SKILL.md không được rỗng.")
        existing = self.state.skills.get(name)
        if existing:
            path = Path(existing["path"])
        else:
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.lower()).strip("-") or "skill"
            path = self.state.skills.root / slug / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        front = f"---\nname: {name}\ndescription: {description}\n---\n\n"
        path.write_text(front + content + "\n", encoding="utf-8")
        self.state.skills.reload()
        self._json({"ok": True, "skills": self.state.skills.list()})

    def _save_mcp(self) -> None:
        body = self._read_json()
        name = str(body.get("name") or "").strip()
        path = self.state.app_dir / "mcp.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        servers = data.get("mcpServers") if isinstance(data.get("mcpServers"), dict) else {}
        if body.get("delete"):
            if name in servers:
                servers.pop(name, None)
                data["mcpServers"] = servers
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                self.state.mcp.reload()
            return self._json({"ok": True, "servers": self.state.mcp.status()})
        if not re.match(r"^[\w.\-]{1,48}$", name):
            return self._error("Tên MCP server chỉ gồm chữ, số, - _ .")
        url = str(body.get("url") or "").strip()
        command = str(body.get("command") or "").strip()
        entry: Dict[str, Any] = {}
        if url:
            entry["url"] = url
            headers = body.get("headers")
            if isinstance(headers, dict) and headers:
                entry["headers"] = headers
        elif command:
            entry["command"] = command
            args = body.get("args")
            if isinstance(args, list):
                entry["args"] = [str(a) for a in args]
            elif str(args or "").strip():
                entry["args"] = str(args).split()
            env = body.get("env")
            if isinstance(env, dict) and env:
                entry["env"] = env
        else:
            return self._error("Cần nhập URL hoặc command cho MCP server.")
        servers[name] = entry
        data["mcpServers"] = servers
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        self.state.mcp.reload()
        self._json({"ok": True, "servers": self.state.mcp.status()})

    def _save_background(self) -> None:
        body = self._read_json()
        name = os.path.basename(str(body.get("name") or "background.png").strip()) or "background.png"
        if not re.match(r"^[\w.\- ()]{1,100}$", name):
            name = "background" + Path(name).suffix
        suffix = Path(name).suffix.lower()
        if suffix not in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"):
            return self._error("Chỉ nhận ảnh PNG, JPG, GIF, WEBP hoặc SVG.")
        try:
            raw = base64.b64decode(str(body.get("data") or ""), validate=False)
        except Exception:
            return self._error("Dữ liệu ảnh không hợp lệ.")
        if not raw or len(raw) > 10 * 1024 * 1024:
            return self._error("Ảnh rỗng hoặc lớn hơn 10 MB.")
        target = _background_dir(self.state.app_dir) / name
        target.write_bytes(raw)
        if body.get("select", True):
            self.state.config["background"] = name
            self.state.persist_config()
        self._json({"ok": True, "name": name, "background": self.state.config.get("background") or ""})

    def _import_sessions(self) -> None:
        body = self._read_json()
        raw = body.get("sessions") if isinstance(body.get("sessions"), list) else []
        if not raw and isinstance(body.get("session"), dict):
            raw = [body["session"]]
        if not raw:
            return self._error("File không có session nào.")
        store = self.state.store
        imported = 0
        for item in raw:
            if not isinstance(item, dict) or not isinstance(item.get("messages"), list):
                continue
            sid = str(item.get("id") or "")
            if not re.match(r"^[A-Za-z0-9_-]{6,64}$", sid) or store.get(sid):
                sid = uuid.uuid4().hex[:16]
            session = dict(item)
            session["id"] = sid
            session.setdefault("title", "Imported chat")
            session.setdefault("created_at", time.time())
            session.setdefault("updated_at", time.time())
            session.setdefault("activity", [])
            totals = session.get("totals") if isinstance(session.get("totals"), dict) else {}
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                totals.setdefault(key, 0)
            session["totals"] = totals
            store.save(session)
            imported += 1
        if not imported:
            return self._error("Không có session hợp lệ để import.")
        self._json({"ok": True, "imported": imported, "sessions": store.list()})

    def _new_session(self) -> None:
        body = self._read_json()
        meta = {"model": self.state.config.get("model", ""), "base_url": self.state.config.get("base_url", "")}
        session = self.state.store.create(str(body.get("title") or "New chat"), meta)
        self._json({"ok": True, "session": session})

    def _upload(self) -> None:
        body = self._read_json()
        sid = str(body.get("session_id") or "shared")
        if not re.match(r"^[A-Za-z0-9_-]{1,64}$", sid):
            sid = "shared"
        target = self.state.app_dir / "upload" / sid
        target.mkdir(parents=True, exist_ok=True)
        files = body.get("files") or []
        saved = []
        for item in files:
            if not isinstance(item, dict):
                continue
            name = os.path.basename(str(item.get("name") or "file.txt"))
            name = re.sub(r"[^\w.\-() ]", "_", name)[:120] or "file.txt"
            try:
                raw = base64.b64decode(str(item.get("data") or ""), validate=False)
            except Exception:
                continue
            if len(raw) > 20 * 1024 * 1024:
                continue
            path = target / name
            suffix = 1
            while path.exists():
                path = target / (f"{Path(name).stem}_{suffix}{Path(name).suffix}")
                suffix += 1
            path.write_bytes(raw)
            rel = str(path.relative_to(self.state.app_dir))
            mime = str(item.get("type") or "") or mimetypes.guess_type(name)[0] or "application/octet-stream"
            inline = None
            data_url = None
            if mime.startswith("image/"):
                # Images are sent to the model as OpenAI `image_url` parts. Keep the
                # data URL in the session so the conversation stays self-contained.
                if len(raw) <= 8 * 1024 * 1024:
                    data_url = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
            elif len(raw) < 200_000:
                try:
                    inline = raw.decode("utf-8")[:20_000]
                except UnicodeDecodeError:
                    inline = None
            saved.append({
                "name": name,
                "path": rel,
                "absolute_path": str(path),
                "size": len(raw),
                "type": mime,
                "inline": inline,
                "data_url": data_url,
                "detail": item.get("detail") or "auto",
                "url": "/api/file?path=" + urllib.parse.quote(rel.replace("upload/", "", 1)),
            })
        self._json({"ok": True, "files": saved})

    def _test_connection(self) -> None:
        body = self._read_json()
        cfg = dict(self.state.config)
        if body.get("config"):
            incoming = body["config"]
            cfg.update(incoming)
            if "provider" not in incoming:
                cfg["provider"] = "custom"
        if providers.is_codex(cfg):
            try:
                models = providers.list_models(cfg)
                return self._json({"ok": True, "reply": f"Codex OK · {len(models)} model"})
            except Exception as exc:
                return self._error(f"Kết nối thất bại: {exc}", 502)
        base = normalize_base_url(cfg.get("base_url"))
        if not base:
            return self._error("Chưa cấu hình base URL")
        if not str(cfg.get("model") or ""):
            return self._error("Thiếu model name")
        headers = {"Content-Type": "application/json", "User-Agent": "termux-agent/1.0"}
        if cfg.get("api_key"):
            headers["Authorization"] = "Bearer " + str(cfg["api_key"])
        headers.update(providers.provider_headers(cfg))
        payload = {
            "model": cfg["model"],
            "messages": [{"role": "user", "content": "Reply with the single word: ok"}],
            "max_tokens": 16,
            "stream": False,
        }
        try:
            req = urllib.request.Request(base + "/chat/completions", data=json.dumps(payload).encode(),
                                         headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=40) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            self._json({"ok": True, "reply": str(text)[:200]})
        except urllib.error.HTTPError as exc:
            self._error(f"HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:500]}", 502)
        except Exception as exc:
            self._error(f"Kết nối thất bại: {exc}", 502)

    def _stop(self) -> None:
        body = self._read_json()
        sid = str(body.get("session_id") or "")
        stopped = self.state.request_cancel(sid) if sid else False
        return self._json({"ok": True, "stopped": stopped})

    def _chat(self) -> None:
        body = self._read_json()
        sid = str(body.get("session_id") or "")
        session = self.state.store.get(sid)
        if not session:
            return self._error("Session not found", 404)
        text = str(body.get("text") or "").strip()
        attachments = body.get("attachments") or []
        if not text and not attachments:
            return self._error("Hãy nhập nội dung hoặc đính kèm file")
        cancel = self.state.begin_cancel(sid)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "close")
        # Chunked framing makes proxies pass every SSE event through at once.
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True

        def write_event(name: str, payload: str) -> None:
            frame = ("event: " + name + "\n" + "data: " + payload + "\n\n").encode("utf-8")
            self.wfile.write(f"{len(frame):x}\r\n".encode("ascii") + frame + b"\r\n")
            self.wfile.flush()

        try:
            try:
                for event in self.state.agent.run(session, text, attachments, cancel=cancel):
                    if cancel.is_set():
                        break
                    payload = json.dumps(event, ensure_ascii=False)
                    try:
                        write_event(str(event.get("type", "message")), payload)
                    except (BrokenPipeError, ConnectionResetError):
                        cancel.set()
                        break
            except Exception as exc:
                # Headers are already sent: report the failure inside the stream
                # instead of writing a second JSON response.
                traceback.print_exc()
                try:
                    write_event("error", json.dumps({"type": "error", "message": f"Server error: {exc}"},
                                                    ensure_ascii=False))
                except Exception:
                    pass
            try:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            except Exception:
                pass
        finally:
            self.state.end_cancel(sid, cancel)

    # ---------------------------------------------------------------- DELETE
    def do_DELETE(self) -> None:
        route = self._route()
        query = self._query()
        if route.startswith("/api/session/"):
            sid = route.rsplit("/", 1)[-1]
            if self.state.store.delete(sid):
                return self._json({"ok": True})
            return self._error("Session not found", 404)
        if route.startswith("/api/endpoints/"):
            endpoint_id = urllib.parse.unquote(route.rsplit("/", 1)[-1])
            self.state.delete_endpoint(endpoint_id)
            return self._json({"ok": True, "config": self.state.public_config()})
        if route == "/api/rules":
            scope = query.get("scope", "rules")
            name = os.path.basename(query.get("name", ""))
            if scope == "workspace":
                workspace = Path(str(self.state.config.get("cwd") or self.state.app_dir)).resolve()
                path = workspace / "AGENTS.md"
            else:
                path = _rules_dir(self.state.app_dir) / name
            if path.is_file():
                path.unlink()
            return self._json({"ok": True, "rules": self._rules_list()})
        if route == "/api/skills":
            self._save_skill_delete(query.get("name", ""))
            return
        if route == "/api/mcp":
            self._mcp_delete(query.get("name", ""))
            return
        if route == "/api/background":
            name = os.path.basename(query.get("file", ""))
            target = _background_dir(self.state.app_dir) / name
            if name and target.is_file():
                target.unlink()
            if self.state.config.get("background") == name:
                self.state.config["background"] = ""
                self.state.persist_config()
            return self._json({"ok": True, "config": self.state.public_config()})
        self._error("Not found", 404)

    def _save_skill_delete(self, name: str) -> None:
        skill = self.state.skills.get(name)
        if not skill:
            return self._error("Skill not found", 404)
        path = Path(skill["path"]).resolve()
        root = self.state.skills.root.resolve()
        if root in path.parents and path.is_file():
            path.unlink()
        self.state.skills.reload()
        self._json({"ok": True, "skills": self.state.skills.list()})

    def _mcp_delete(self, name: str) -> None:
        path = self.state.app_dir / "mcp.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            data = {}
        servers = data.get("mcpServers") if isinstance(data, dict) and isinstance(data.get("mcpServers"), dict) else {}
        if name in servers:
            servers.pop(name, None)
            data["mcpServers"] = servers
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            self.state.mcp.reload()
        self._json({"ok": True, "servers": self.state.mcp.status()})


def main() -> None:
    parser = argparse.ArgumentParser(description="Termux Agent web server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8080)))
    parser.add_argument("--dir", default=str(APP_DIR), help="application data directory")
    args = parser.parse_args()
    app_dir = Path(args.dir).resolve()
    Handler.state = AppState(app_dir)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    cfg = Handler.state.config
    print(f"Termux Agent ready at http://{args.host}:{args.port}", flush=True)
    print(f"base_url={cfg.get('base_url') or '(unset)'}  model={cfg.get('model') or '(unset)'}", flush=True)
    print(f"sessions={app_dir / 'session'}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
