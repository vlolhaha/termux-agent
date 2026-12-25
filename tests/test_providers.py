import base64
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import providers


def fake_jwt(claims: dict) -> str:
    def part(obj: dict) -> str:
        raw = json.dumps(obj).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    return part({"alg": "none"}) + "." + part(claims) + ".sig"


CODEX_ID_TOKEN = fake_jwt({
    "https://api.openai.com/auth": {"chatgpt_account_id": "acct_123"},
})


class FakeRequest:
    """Route providers._request calls to queued (status, body) responses."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        for key, response in list(self.routes.items()):
            if key in url:
                if isinstance(response, list):
                    return response.pop(0)
                return response
        raise AssertionError("unexpected URL: " + url)


class CodexDeviceTest(unittest.TestCase):
    def test_start_device(self):
        fake = FakeRequest({"/deviceauth/usercode": (200, {"device_auth_id": "d1", "user_code": "AB-12", "interval": "5"})})
        with mock.patch.object(providers, "_request", fake):
            flow = providers.start_device("openai-codex")
        self.assertEqual(flow["device_code"], "d1")
        self.assertEqual(flow["user_code"], "AB-12")
        self.assertEqual(flow["verification_uri"], "https://auth.openai.com/codex/device")
        self.assertEqual(flow["interval"], 8)
        self.assertEqual(fake.calls[0][1]["payload"], {"client_id": providers.CODEX_CLIENT_ID, "scope": providers.CODEX_SCOPE})
        self.assertIn("api.connectors.read", providers.CODEX_SCOPE)
        self.assertIn("api.connectors.invoke", providers.CODEX_SCOPE)

    def test_poll_pending_then_tokens(self):
        routes = {
            "/deviceauth/token": (403, {"error": "authorization_pending"}),
        }
        fake = FakeRequest(routes)
        with mock.patch.object(providers, "_request", fake):
            self.assertEqual(providers.poll_device("openai-codex", "d1", "AB-12"), ("pending", None))
            routes["/deviceauth/token"] = (200, {"authorization_code": "code1", "code_verifier": "ver1"})
            routes["/oauth/token"] = (200, {
                "access_token": "at", "refresh_token": "rt", "id_token": CODEX_ID_TOKEN, "expires_in": 3600,
            })
            status, creds = providers.poll_device("openai-codex", "d1", "AB-12")
        self.assertEqual(status, "ok")
        self.assertEqual(creds["access_token"], "at")
        self.assertEqual(creds["refresh_token"], "rt")
        self.assertEqual(creds["account_id"], "acct_123")
        self.assertEqual(creds["provider"], "openai-codex")
        self.assertGreater(creds["expires_at"], time.time() + 3000)
        token_call = fake.calls[-1]
        self.assertEqual(token_call[1]["payload"]["code_verifier"], "ver1")
        self.assertEqual(token_call[1]["payload"]["grant_type"], "authorization_code")
        self.assertTrue(token_call[1]["form"])

    def test_refresh_expired_token(self):
        config = {
            "provider": "openai-codex",
            "oauth": {"provider": "openai-codex", "access_token": "old", "refresh_token": "rt",
                      "expires_at": time.time() - 10, "account_id": "acct_123"},
            "api_key": "old",
        }
        fake = FakeRequest({"/oauth/token": (200, {"access_token": "new", "refresh_token": "rt2", "expires_in": 3600})})
        with mock.patch.object(providers, "_request", fake):
            changed = providers.ensure_fresh(config)
        self.assertTrue(changed)
        self.assertEqual(config["api_key"], "new")
        self.assertEqual(config["oauth"]["access_token"], "new")
        self.assertEqual(config["oauth"]["refresh_token"], "rt2")
        self.assertEqual(config["oauth"]["account_id"], "acct_123")
        self.assertEqual(fake.calls[0][1]["payload"]["grant_type"], "refresh_token")
        self.assertEqual(fake.calls[0][1]["payload"]["scope"], providers.CODEX_SCOPE)

    def test_fresh_token_is_not_refreshed(self):
        config = {
            "provider": "openai-codex",
            "oauth": {"provider": "openai-codex", "access_token": "ok", "refresh_token": "rt",
                      "expires_at": time.time() + 3600},
        }
        fake = FakeRequest({})
        with mock.patch.object(providers, "_request", fake):
            self.assertFalse(providers.ensure_fresh(config))
        self.assertEqual(fake.calls, [])

    def test_poll_error_is_reported(self):
        fake = FakeRequest({"/deviceauth/token": (400, {"error": "invalid_grant"})})
        with mock.patch.object(providers, "_request", fake):
            status, payload = providers.poll_device("openai-codex", "d1", "AB-12")
        self.assertEqual(status, "error")
        self.assertIn("invalid_grant", payload)


class CopilotDeviceTest(unittest.TestCase):
    def test_device_flow(self):
        routes = {
            "/login/device/code": (200, {"device_code": "dc", "user_code": "WXYZ-1234",
                                         "verification_uri": "https://github.com/login/device",
                                         "interval": 5, "expires_in": 900}),
            "/login/oauth/access_token": (200, {"error": "authorization_pending"}),
            "/copilot_internal/v2/token": (200, {"token": "tid=1;exp=9999999999;proxy-ep=proxy.individual.githubcopilot.com",
                                                  "expires_at": 9999999999}),
        }
        fake = FakeRequest(routes)
        with mock.patch.object(providers, "_request", fake):
            flow = providers.start_device("github-copilot")
            self.assertEqual(flow["user_code"], "WXYZ-1234")
            self.assertEqual(providers.poll_device("github-copilot", "dc", "WXYZ-1234"), ("pending", None))
            routes["/login/oauth/access_token"] = (200, {"access_token": "ghu_test"})
            status, creds = providers.poll_device("github-copilot", "dc", "WXYZ-1234")
        self.assertEqual(status, "ok")
        self.assertEqual(creds["github_token"], "ghu_test")
        self.assertEqual(creds["access_token"], "tid=1;exp=9999999999;proxy-ep=proxy.individual.githubcopilot.com")
        self.assertEqual(creds["api_base"], "https://api.individual.githubcopilot.com")
        self.assertEqual(creds["provider"], "github-copilot")

    def test_apply_and_headers(self):
        config = {"provider": "github-copilot",
                  "oauth": {"provider": "github-copilot", "access_token": "ctok", "expires_at": time.time() + 3600,
                            "github_token": "ghu_x", "api_base": "https://api.githubcopilot.com"}}
        fake = FakeRequest({"/models": (200, {"data": [{"id": "gpt-4.1"}, {"id": "text-embedding-3-small"}]})})
        with mock.patch.object(providers, "_request", fake):
            providers.apply_provider(config, "github-copilot", credentials=config["oauth"])
        self.assertEqual(config["model"], "gpt-4.1")
        self.assertEqual(config["base_url"], "https://api.githubcopilot.com")
        headers = providers.provider_headers(config)
        self.assertIn("Editor-Version", headers)
        self.assertEqual(headers["Copilot-Integration-Id"], "vscode-chat")


class ApiKeyProviderTest(unittest.TestCase):
    def test_gemini_models_and_default_model(self):
        config = {}
        fake = FakeRequest({"/models": (200, {"data": [{"id": "models/gemini-2.5-pro"}, {"id": "models/gemini-2.5-flash"}]})})
        with mock.patch.object(providers, "_request", fake):
            providers.apply_provider(config, "gemini", api_key="g-key", strict=True)
        self.assertEqual(config["provider"], "gemini")
        self.assertEqual(config["base_url"], providers.GEMINI_BASE)
        self.assertEqual(config["api_key"], "g-key")
        self.assertEqual(config["model"], "gemini-2.5-flash")
        self.assertEqual(fake.calls[0][0], providers.GEMINI_BASE + "/models")
        self.assertEqual(fake.calls[0][1]["headers"]["Authorization"], "Bearer g-key")

    def test_openai_bad_key_raises(self):
        config = {"model": "keep-me"}
        fake = FakeRequest({"/models": (401, {"error": {"message": "Incorrect API key provided"}})})
        with mock.patch.object(providers, "_request", fake):
            with self.assertRaises(providers.ProviderError) as ctx:
                providers.apply_provider(config, "openai", api_key="bad", strict=True)
        self.assertIn("Incorrect API key", str(ctx.exception))
        self.assertEqual(config.get("model"), "keep-me")

    def test_list_models_requires_base(self):
        with self.assertRaises(providers.ProviderError):
            providers.list_models({"provider": "custom", "base_url": ""})

    def test_verify_github_token(self):
        fake = FakeRequest({"api.github.com/user": (200, {"login": "octocat"})})
        with mock.patch.object(providers, "_request", fake):
            creds = providers.verify_github_token("ghp_x")
        self.assertEqual(creds, {"token": "ghp_x", "login": "octocat"})
        self.assertEqual(fake.calls[0][1]["headers"]["Authorization"], "Bearer ghp_x")
        fake = FakeRequest({"api.github.com/user": (401, {"message": "Bad credentials"})})
        with mock.patch.object(providers, "_request", fake):
            with self.assertRaises(providers.ProviderError):
                providers.verify_github_token("bad")

    def test_pick_model(self):
        self.assertEqual(providers.pick_model("openai-codex", ["gpt-5.1-codex", "gpt-5.1-codex-mini"]), "gpt-5.1-codex")
        self.assertEqual(providers.pick_model("openai", ["gpt-4o-mini", "gpt-4o"]), "gpt-4o-mini")
        self.assertEqual(providers.pick_model("gemini", ["gemini-2.5-pro", "gemini-2.5-flash"]), "gemini-2.5-flash")


if __name__ == "__main__":
    unittest.main()
