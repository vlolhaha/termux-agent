"""Provider connections for the agent (standard library only).

Supported logins:
  * openai-codex    - ChatGPT account via OAuth device code (Codex backend)
  * openai          - OpenAI API key
  * github-copilot  - GitHub Copilot via OAuth device code
  * gemini          - Google Gemini API key (OpenAI-compatible endpoint)

All HTTP goes through ``_request`` so tests can patch a single function.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


class ProviderError(Exception):
    """A connection / authentication error with a user-readable message."""


# ----------------------------------------------------------------- constants
CODEX_CLIENT_ID = "app_EMoamEEZ73f0CkXaXp7hrann"
# Codex CLI asks for the connector scopes too. Without them the Codex backend
# rejects the token and free ChatGPT accounts get HTTP 429 insufficient_quota.
CODEX_SCOPE = "openid profile email offline_access api.connectors.read api.connectors.invoke"
CODEX_ISSUER = "https://auth.openai.com"
CODEX_BASE = "https://chatgpt.com/backend-api/codex"
CODEX_ORIGINATOR = "codex_cli_rs"
CODEX_VERSION = "0.160.0"

COPILOT_CLIENT_ID = "Iv1.b507a08c87ecfe98"
COPILOT_DEVICE_URL = "https://github.com/login/device/code"
COPILOT_ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
COPILOT_SESSION_URL = "https://api.github.com/copilot_internal/v2/token"
COPILOT_BASE = "https://api.githubcopilot.com"

OPENAI_BASE = "https://api.openai.com/v1"
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"

PROVIDERS: List[Dict[str, str]] = [
    {
        "id": "openai-codex",
        "name": "OpenAI · ChatGPT (device code)",
        "auth": "device",
        "description": "Đăng nhập bằng tài khoản ChatGPT và dùng model Codex theo gói của bạn (kể cả gói Free). Nên dùng đăng nhập bằng trình duyệt (có đủ quyền connectors).",
    },
    {
        "id": "openai",
        "name": "OpenAI API key",
        "auth": "apikey",
        "description": "Dùng API key từ platform.openai.com. Tính phí theo token.",
    },
    {
        "id": "github-copilot",
        "name": "GitHub Copilot (device code)",
        "auth": "device",
        "description": "Đăng nhập bằng tài khoản GitHub có Copilot (Free/Pro/Business) qua mã thiết bị.",
    },
    {
        "id": "gemini",
        "name": "Google Gemini (API key)",
        "auth": "apikey",
        "description": "Dùng API key từ Google AI Studio, qua endpoint tương thích OpenAI.",
    },
    {
        "id": "github",
        "name": "GitHub token (push, pull, repo)",
        "auth": "token",
        "description": "Gắn Personal Access Token để agent dùng git/gh: push source, pull, tạo repo, xem issue. Không đổi model đang dùng.",
    },
]
PROVIDERS_BY_ID: Dict[str, Dict[str, str]] = {p["id"]: p for p in PROVIDERS}

PREFERRED_MODELS: Dict[str, List[str]] = {
    "openai-codex": ["gpt-5.1-codex", "gpt-5-codex", "gpt-5.2", "gpt-5.1", "gpt-5", "gpt-4.1"],
    "openai": ["gpt-5.1", "gpt-5", "gpt-4.1", "gpt-4o-mini", "gpt-4o"],
    "github-copilot": ["gpt-4.1", "gpt-5", "gpt-5-mini", "claude-sonnet-4", "gpt-4o"],
    "gemini": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
}
DEFAULT_MODELS: Dict[str, str] = {
    "openai-codex": "gpt-5.1-codex",
    "openai": "gpt-4o-mini",
    "github-copilot": "gpt-4.1",
    "gemini": "gemini-2.5-flash",
}


# --------------------------------------------------------------------- helpers
def _int(value: Any, default: int) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _message(data: Any, code: int) -> str:
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict):
            text = error.get("message") or error.get("code") or error.get("error")
            if text:
                return str(text)[:500]
        elif error:
            return str(error)[:500]
        for key in ("message", "detail", "error_description", "raw"):
            if data.get(key):
                return str(data[key])[:500]
    return f"HTTP {code}"


def _request(url: str, *, payload: Optional[Dict[str, Any]] = None,
             headers: Optional[Dict[str, str]] = None, form: bool = False,
             timeout: int = 20) -> Tuple[int, Dict[str, Any]]:
    """Small HTTP helper. Returns (status_code, json_object) without raising on HTTP errors."""
    hdrs = {"Accept": "application/json", "User-Agent": "termux-agent/1.0"}
    hdrs.update(headers or {})
    data = None
    if payload is not None:
        if form:
            data = urllib.parse.urlencode(payload).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
        else:
            data = json.dumps(payload).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs,
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = resp.status
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        code = exc.code
        raw = exc.read().decode("utf-8", "replace")
    except Exception as exc:  # URLError, timeout, ssl...
        reason = getattr(exc, "reason", None) or str(exc)
        raise ProviderError(f"Không kết nối được tới {urllib.parse.urlparse(url).netloc}: {reason}") from exc
    try:
        obj = json.loads(raw) if raw.strip() else {}
    except ValueError:
        obj = {"raw": raw[:500]}
    if not isinstance(obj, dict):
        obj = {"raw": obj}
    return code, obj


def _jwt_claims(token: Any) -> Dict[str, Any]:
    try:
        part = str(token or "").split(".")[1]
        part += "=" * (-len(part) % 4)
        claims = json.loads(base64.urlsafe_b64decode(part).decode("utf-8"))
        return claims if isinstance(claims, dict) else {}
    except Exception:
        return {}


def extract_account_id(tokens: Dict[str, Any]) -> str:
    for key in ("id_token", "access_token"):
        claims = _jwt_claims(tokens.get(key))
        nested = claims.get("https://api.openai.com/auth")
        candidate = claims.get("chatgpt_account_id")
        if not candidate and isinstance(nested, dict):
            candidate = nested.get("chatgpt_account_id")
        if not candidate and isinstance(claims.get("organizations"), list) and claims["organizations"]:
            first = claims["organizations"][0]
            if isinstance(first, dict):
                candidate = first.get("id")
        if isinstance(candidate, str) and candidate:
            return candidate
    return ""


def _codex_credentials(tokens: Dict[str, Any], previous: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    previous = previous or {}
    expires_in = tokens.get("expires_in")
    if expires_in not in (None, ""):
        expires_at = time.time() + float(expires_in)
    else:
        expires_at = float(previous.get("expires_at") or 0)
    return {
        "provider": "openai-codex",
        "access_token": str(tokens["access_token"]),
        "refresh_token": str(tokens.get("refresh_token") or previous.get("refresh_token") or ""),
        "expires_at": expires_at,
        "account_id": extract_account_id(tokens) or str(previous.get("account_id") or ""),
    }


# --------------------------------------------------------------- device flows
def start_device(provider_id: str) -> Dict[str, Any]:
    """Start a device-code login. Returns the public flow info plus device_code."""
    if provider_id == "openai-codex":
        code, data = _request(
            CODEX_ISSUER + "/api/accounts/deviceauth/usercode",
            payload={"client_id": CODEX_CLIENT_ID, "scope": CODEX_SCOPE},
        )
        if code != 200 or not data.get("user_code") or not data.get("device_auth_id"):
            raise ProviderError("Không bắt đầu được đăng nhập OpenAI: " + _message(data, code))
        return {
            "provider": provider_id,
            "device_code": str(data["device_auth_id"]),
            "user_code": str(data["user_code"]),
            "verification_uri": CODEX_ISSUER + "/codex/device",
            "interval": _int(data.get("interval"), 5) + 3,
            "expires_in": 900,
        }
    if provider_id == "github-copilot":
        code, data = _request(
            COPILOT_DEVICE_URL,
            payload={"client_id": COPILOT_CLIENT_ID, "scope": "read:user"},
            headers={"Accept": "application/json"},
            form=True,
        )
        if code != 200 or not data.get("user_code") or not data.get("device_code"):
            raise ProviderError("Không bắt đầu được đăng nhập GitHub: " + _message(data, code))
        return {
            "provider": provider_id,
            "device_code": str(data["device_code"]),
            "user_code": str(data["user_code"]),
            "verification_uri": str(data.get("verification_uri") or "https://github.com/login/device"),
            "interval": _int(data.get("interval"), 5),
            "expires_in": _int(data.get("expires_in"), 900),
        }
    raise ProviderError("Provider này không dùng đăng nhập bằng mã thiết bị.")


def _copilot_session(github_token: str) -> Dict[str, Any]:
    code, data = _request(
        COPILOT_SESSION_URL,
        headers={
            "Authorization": "token " + github_token,
            "Editor-Version": "vscode/1.95.0",
            "Editor-Plugin-Version": "copilot-chat/0.26.0",
            "Copilot-Integration-Id": "vscode-chat",
            "X-GitHub-Api-Version": "2025-04-01",
            "User-Agent": "GitHubCopilotChat/0.26.0",
        },
    )
    if code != 200 or not data.get("token"):
        raise ProviderError("Không lấy được Copilot token: " + _message(data, code))
    token = str(data["token"])
    expires_at = _int(data.get("expires_at"), 0)
    api_base = COPILOT_BASE
    endpoints = data.get("endpoints")
    if isinstance(endpoints, dict) and endpoints.get("api"):
        api_base = str(endpoints["api"]).rstrip("/")
    params: Dict[str, str] = {}
    for part in token.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            params[key.strip()] = value.strip()
    if not expires_at and params.get("exp"):
        expires_at = _int(params.get("exp"), 0)
    proxy_ep = params.get("proxy-ep")
    if proxy_ep and api_base == COPILOT_BASE:
        host = proxy_ep[6:] if proxy_ep.startswith("proxy.") else proxy_ep
        api_base = "https://api." + host if proxy_ep.startswith("proxy.") else "https://" + host
    if not expires_at:
        expires_at = int(time.time()) + 25 * 60
    return {
        "provider": "github-copilot",
        "github_token": github_token,
        "access_token": token,
        "expires_at": float(expires_at),
        "api_base": api_base,
    }


def poll_device(provider_id: str, device_code: str, user_code: str) -> Tuple[str, Any]:
    """Poll a pending device login.

    Returns ("pending", None), ("ok", credentials) or ("error", message).
    """
    if provider_id == "openai-codex":
        try:
            code, data = _request(
                CODEX_ISSUER + "/api/accounts/deviceauth/token",
                payload={"device_auth_id": device_code, "user_code": user_code},
            )
        except ProviderError as exc:
            return "error", str(exc)
        if code in (403, 404):
            return "pending", None
        if code != 200:
            return "error", _message(data, code)
        grant_code = data.get("authorization_code")
        verifier = data.get("code_verifier")
        if not grant_code:
            return "pending", None
        try:
            code, tokens = _request(
                CODEX_ISSUER + "/oauth/token",
                payload={
                    "grant_type": "authorization_code",
                    "code": str(grant_code),
                    "redirect_uri": CODEX_ISSUER + "/deviceauth/callback",
                    "client_id": CODEX_CLIENT_ID,
                    "code_verifier": str(verifier or ""),
                },
                form=True,
            )
        except ProviderError as exc:
            return "error", str(exc)
        if code != 200 or not tokens.get("access_token"):
            return "error", "Đổi mã lấy token thất bại: " + _message(tokens, code)
        return "ok", _codex_credentials(tokens)

    if provider_id == "github-copilot":
        try:
            code, data = _request(
                COPILOT_ACCESS_TOKEN_URL,
                payload={
                    "client_id": COPILOT_CLIENT_ID,
                    "device_code": device_code,
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                },
                headers={"Accept": "application/json"},
                form=True,
            )
        except ProviderError as exc:
            return "error", str(exc)
        if code == 200 and data.get("access_token"):
            try:
                return "ok", _copilot_session(str(data["access_token"]))
            except ProviderError as exc:
                return "error", str(exc)
        error = str(data.get("error") or "")
        if error in ("authorization_pending", "slow_down"):
            return "pending", None
        if error == "expired_token":
            return "error", "Mã đăng nhập đã hết hạn. Hãy thử lại."
        if error == "access_denied":
            return "error", "Bạn đã từ chối đăng nhập."
        return "error", "Đăng nhập GitHub thất bại: " + _message(data, code)

    return "error", "Provider này không dùng đăng nhập bằng mã thiết bị."


CODEX_REDIRECT_URI = "http://localhost:1455/auth/callback"


def start_codex_pkce() -> Dict[str, Any]:
    """Browser OAuth (PKCE) for ChatGPT, same flow and scopes as Codex CLI."""
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(24)
    query = urllib.parse.urlencode({
        "response_type": "code",
        "client_id": CODEX_CLIENT_ID,
        "redirect_uri": CODEX_REDIRECT_URI,
        "scope": CODEX_SCOPE,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "id_token_add_organizations": "true",
        "codex_cli_simplified_flow": "true",
        "state": state,
        "originator": CODEX_ORIGINATOR,
    })
    return {
        "provider": "openai-codex",
        "url": CODEX_ISSUER + "/oauth/authorize?" + query,
        "state": state,
        "verifier": verifier,
        "redirect_uri": CODEX_REDIRECT_URI,
    }


def exchange_codex_code(code: str, verifier: str) -> Dict[str, Any]:
    """Exchange an authorization code from the PKCE flow for ChatGPT tokens."""
    value = str(code or "").strip()
    if not value:
        raise ProviderError("Thiếu mã uỷ quyền.")
    code, data = _request(
        CODEX_ISSUER + "/oauth/token",
        payload={
            "grant_type": "authorization_code",
            "code": value,
            "redirect_uri": CODEX_REDIRECT_URI,
            "client_id": CODEX_CLIENT_ID,
            "code_verifier": str(verifier or ""),
        },
        form=True,
    )
    if code != 200 or not data.get("access_token"):
        raise ProviderError("Đổi mã lấy token thất bại: " + _message(data, code))
    return _codex_credentials(data)


# ----------------------------------------------------------------- token refresh
def ensure_fresh(config: Dict[str, Any]) -> bool:
    """Refresh the provider token when it is (almost) expired. Returns True if config changed."""
    provider = str(config.get("provider") or "")
    oauth = config.get("oauth")
    if not isinstance(oauth, dict) or oauth.get("provider") != provider:
        return False
    now = time.time()
    if provider == "openai-codex":
        if oauth.get("access_token") and float(oauth.get("expires_at") or 0) > now + 120:
            return False
        refresh_token = str(oauth.get("refresh_token") or "")
        if not refresh_token:
            return False
        code, data = _request(
            CODEX_ISSUER + "/oauth/token",
            payload={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": CODEX_CLIENT_ID,
                "scope": CODEX_SCOPE,
            },
            form=True,
        )
        if code != 200 or not data.get("access_token"):
            raise ProviderError("Phiên OpenAI đã hết hạn và không làm mới được. Hãy /connect lại. " + _message(data, code))
        creds = _codex_credentials(data, previous=oauth)
        config["oauth"] = creds
        config["api_key"] = creds["access_token"]
        return True
    if provider == "github-copilot":
        if oauth.get("access_token") and float(oauth.get("expires_at") or 0) > now + 60:
            return False
        github_token = str(oauth.get("github_token") or "")
        if not github_token:
            return False
        creds = _copilot_session(github_token)
        config["oauth"] = creds
        config["api_key"] = creds["access_token"]
        config["base_url"] = creds.get("api_base") or COPILOT_BASE
        return True
    return False


# ---------------------------------------------------------------------- headers
def is_codex(config: Dict[str, Any]) -> bool:
    return str(config.get("provider") or "") == "openai-codex"


def provider_headers(config: Dict[str, Any]) -> Dict[str, str]:
    provider = str(config.get("provider") or "")
    oauth = config.get("oauth") if isinstance(config.get("oauth"), dict) else {}
    if provider == "openai-codex":
        headers = {"originator": CODEX_ORIGINATOR, "User-Agent": f"codex_cli_rs/{CODEX_VERSION}"}
        if oauth.get("account_id"):
            headers["chatgpt-account-id"] = str(oauth["account_id"])
        return headers
    if provider == "github-copilot":
        return {
            "Editor-Version": "vscode/1.95.0",
            "Editor-Plugin-Version": "copilot-chat/0.26.0",
            "Copilot-Integration-Id": "vscode-chat",
            "X-GitHub-Api-Version": "2025-04-01",
            "User-Agent": "GitHubCopilotChat/0.26.0",
            "Openai-Intent": "conversation-edits",
        }
    return {}


# ----------------------------------------------------------------------- models
def _plain_base(base: Any) -> str:
    value = str(base or "").strip().rstrip("/")
    if not value:
        return ""
    if value.endswith("/chat/completions"):
        value = value[:-len("/chat/completions")].rstrip("/")
    return value


def _openai_base(config: Dict[str, Any]) -> str:
    provider = str(config.get("provider") or "")
    if provider == "gemini":
        return GEMINI_BASE
    if provider == "openai":
        return OPENAI_BASE
    value = _plain_base(config.get("base_url"))
    if not value:
        return ""
    if value.endswith("/v1") or "/v1beta" in value:
        return value
    return value + "/v1"


def pick_model(provider_id: str, models: List[str]) -> str:
    if not models:
        return DEFAULT_MODELS.get(provider_id, "")
    cleaned = [m for m in models if isinstance(m, str) and m]
    for wanted in PREFERRED_MODELS.get(provider_id, []):
        if wanted in cleaned:
            return wanted
    wanted_list = PREFERRED_MODELS.get(provider_id, [])
    for wanted in wanted_list:
        for candidate in cleaned:
            if candidate.startswith(wanted):
                return candidate
    for candidate in cleaned:
        lower = candidate.lower()
        if "embed" in lower or "whisper" in lower or "tts" in lower or "dall-e" in lower or "moderation" in lower:
            continue
        return candidate
    return cleaned[0]


def list_models(config: Dict[str, Any]) -> List[str]:
    """List model ids for the active provider. Raises ProviderError on failure."""
    if ensure_fresh(config):
        hook = config.get("_persist_hook")
        if callable(hook):
            try:
                hook()
            except Exception:
                pass
    provider = str(config.get("provider") or "")
    if provider == "openai-codex":
        base = _plain_base(config.get("base_url")) or CODEX_BASE
        if base.endswith("/responses"):
            base = base[:-len("/responses")]
        headers = {"Accept": "application/json"}
        key = str(config.get("api_key") or "").strip()
        if key:
            headers["Authorization"] = "Bearer " + key
        headers.update(provider_headers(config))
        code, data = _request(f"{base}/models?client_version={CODEX_VERSION}", headers=headers)
        if code != 200:
            raise ProviderError("Không lấy được model Codex: " + _message(data, code))
        raw = data.get("models") or data.get("data") or []
        out: List[str] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            slug = item.get("slug") or item.get("id")
            if slug and str(item.get("visibility") or "") != "hide":
                out.append(str(slug))
        return out

    if provider == "github-copilot":
        oauth = config.get("oauth") if isinstance(config.get("oauth"), dict) else {}
        base = _plain_base(config.get("base_url")) or str(oauth.get("api_base") or COPILOT_BASE)
        headers = {"Accept": "application/json"}
        key = str(config.get("api_key") or "").strip()
        if key:
            headers["Authorization"] = "Bearer " + key
        headers.update(provider_headers(config))
        code, data = _request(base + "/models", headers=headers)
        if code != 200:
            raise ProviderError("Không lấy được model Copilot: " + _message(data, code))
        items = data.get("data") if isinstance(data.get("data"), list) else []
        out = []
        for item in items:
            if isinstance(item, dict) and item.get("id"):
                name = str(item["id"])
                if "embedding" in name.lower():
                    continue
                out.append(name)
        return out

    base = _openai_base(config)
    if not base:
        raise ProviderError("Chưa cấu hình base URL")
    headers = {"Accept": "application/json"}
    key = str(config.get("api_key") or "").strip()
    if key:
        headers["Authorization"] = "Bearer " + key
    code, data = _request(base + "/models", headers=headers)
    if code != 200:
        raise ProviderError("Không lấy được danh sách model: " + _message(data, code))
    items = data.get("data") if isinstance(data.get("data"), list) else []
    out = []
    for item in items:
        if isinstance(item, dict) and item.get("id"):
            name = str(item["id"])
            if name.startswith("models/"):
                name = name[len("models/"):]
            out.append(name)
    return out


def verify_github_token(token: str) -> Dict[str, str]:
    """Check a GitHub token and return the account it belongs to."""
    value = str(token or "").strip()
    if not value:
        raise ProviderError("Hãy nhập GitHub token.")
    code, data = _request(
        "https://api.github.com/user",
        headers={
            "Authorization": "Bearer " + value,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    if code != 200 or not data.get("login"):
        raise ProviderError("GitHub token không hợp lệ hoặc thiếu quyền: " + _message(data, code))
    return {"token": value, "login": str(data["login"])}


# ---------------------------------------------------------------------- apply
def apply_provider(config: Dict[str, Any], provider_id: str,
                   credentials: Optional[Dict[str, Any]] = None,
                   api_key: Optional[str] = None,
                   model: Optional[str] = None,
                   strict: bool = False) -> Dict[str, Any]:
    """Write provider settings into ``config`` (in place) and pick a default model."""
    if provider_id not in PROVIDERS_BY_ID:
        raise ProviderError("Provider không hợp lệ.")
    if provider_id == "openai-codex":
        oauth = dict(credentials or {})
        if not oauth.get("access_token"):
            raise ProviderError("Thiếu token đăng nhập OpenAI.")
        oauth["provider"] = "openai-codex"
        config["oauth"] = oauth
        config["base_url"] = CODEX_BASE
        config["api_key"] = str(oauth.get("access_token") or "")
    elif provider_id == "github-copilot":
        oauth = dict(credentials or {})
        if not oauth.get("access_token"):
            raise ProviderError("Thiếu token đăng nhập GitHub Copilot.")
        oauth["provider"] = "github-copilot"
        config["oauth"] = oauth
        config["base_url"] = str(oauth.get("api_base") or COPILOT_BASE)
        config["api_key"] = str(oauth.get("access_token") or "")
    elif provider_id == "openai":
        key = str(api_key or "").strip()
        if not key:
            raise ProviderError("Thiếu API key.")
        config["oauth"] = {}
        config["base_url"] = OPENAI_BASE
        config["api_key"] = key
    elif provider_id == "gemini":
        key = str(api_key or "").strip()
        if not key:
            raise ProviderError("Thiếu API key.")
        config["oauth"] = {}
        config["base_url"] = GEMINI_BASE
        config["api_key"] = key
    config["provider"] = provider_id
    try:
        models = list_models(config)
    except ProviderError:
        if strict:
            raise
        models = []
    if model:
        config["model"] = str(model)
    elif models:
        config["model"] = pick_model(provider_id, models)
    elif not config.get("model"):
        config["model"] = DEFAULT_MODELS.get(provider_id, "")
    return config
