"""Shared test helpers. No test touches the network: the wrapped service is always a fake."""

from __future__ import annotations

import base64
import hashlib
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from starlette.testclient import TestClient

import config
import oauth
import server

SETUP = "s" * 40
DOMAIN = "app.example.com"
BASE = f"https://{DOMAIN}"
CALLBACK = oauth.CLAUDE_CALLBACK
VERIFIER = "v" * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")
API_KEY = "test-api-key-123"


def make_config(**changes: Any) -> config.Config:
    values: dict[str, Any] = {
        "name": "test-mcp",
        "domain": DOMAIN,
        "setup_secret": SETUP,
        "api_base": "https://api.test",
        "api_key": API_KEY,
        "cache_seconds": 300,
    }
    return config.Config(**{**values, **changes})


class Reply:
    def __init__(self, status: int = 200, body: Any = None, raise_json: bool = False):
        self.status_code, self.ok, self._body, self._raise = status, status < 400, body, raise_json
        self.text = f"secret body {API_KEY}"

    def json(self) -> Any:
        if self._raise:
            raise ValueError("not json")
        return self._body


class FakeService:
    """Stands in for requests.Session. Records every call so tests can check how it was used."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.status = 200
        self.body: Any = {"id": "abc", "name": "Thing", "empty": None}
        self.error: Exception | None = None
        self.raise_json = False

    def get(self, url: str, **kwargs: Any) -> Reply:
        self.calls.append({"url": url, **kwargs})
        if self.error:
            raise self.error
        return Reply(self.status, self.body, self.raise_json)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    for name in ("DATA_DIR", "RAILWAY_VOLUME_MOUNT_PATH", "RAILWAY_ENVIRONMENT_ID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))


@pytest.fixture
def service() -> FakeService:
    return FakeService()


@pytest.fixture
def browser(service: FakeService) -> Any:
    with TestClient(server.create_app(make_config(), http=service), base_url=BASE, follow_redirects=False) as client:
        yield client


# ---------------------------------------------------------------- OAuth flow helpers


def query(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def register(browser: TestClient, redirect: str = CALLBACK) -> Any:
    return browser.post(
        "/register",
        json={"client_name": "Claude", "redirect_uris": [redirect], "token_endpoint_auth_method": "none"},
    )


def authorize(browser: TestClient, client_id: str, redirect: str = CALLBACK) -> str:
    reply = browser.get(
        "/authorize",
        params={
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect,
            "state": "claude-state",
            "code_challenge": CHALLENGE,
            "code_challenge_method": "S256",
            "scope": oauth.SCOPE,
        },
    )
    assert reply.status_code == 302, reply.text
    return query(reply.headers["location"])["request"]


def consent(browser: TestClient, request_id: str, code: str | None = SETUP, action: str = "allow") -> Any:
    shown = browser.get("/connect", params={"request": request_id})
    assert shown.status_code == 200
    data = {"request": request_id, "form_token": browser.cookies.get("connect_form"), "action": action}
    if code is not None:
        data["setup_code"] = code
    return browser.post("/connect", data=data)


def exchange(browser: TestClient, client_id: str, code: str, verifier: str = VERIFIER) -> Any:
    return browser.post(
        "/token",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "code": code,
            "redirect_uri": CALLBACK,
            "code_verifier": verifier,
        },
    )


def refresh(browser: TestClient, client_id: str, token: str) -> Any:
    return browser.post("/token", data={"grant_type": "refresh_token", "client_id": client_id, "refresh_token": token})


def connect(browser: TestClient, code: str | None = SETUP) -> tuple[str, str]:
    """Run the whole connection as Claude would. Returns (client_id, authorization code)."""
    client_id = register(browser).json()["client_id"]
    back = consent(browser, authorize(browser, client_id), code)
    assert back.status_code == 303, back.text
    assert back.headers["location"].startswith(CALLBACK)
    returned = query(back.headers["location"])
    assert returned["state"] == "claude-state"
    return client_id, returned["code"]


def tokens(browser: TestClient) -> dict[str, Any]:
    client_id, code = connect(browser)
    issued: dict[str, Any] = exchange(browser, client_id, code).json()
    return {**issued, "client_id": client_id}


def call(browser: TestClient, token: str | None, method: str = "tools/list", params: Any = None) -> Any:
    headers = {"Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return browser.post(
        "/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    )
