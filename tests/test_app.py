"""Settings, storage, formatting and the plain HTTP routes."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from starlette.testclient import TestClient

import auth
import config
import fmt
import oauth
import storage
from conftest import make_config


def test_health(browser: TestClient) -> None:
    assert browser.get("/health").text == "ok"


def test_config_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "My-App.up.railway.app")
    monkeypatch.setenv("SETUP_SECRET", "  " + "a" * 40 + "  ")
    monkeypatch.setenv("SERVICE_API_BASE", "https://api.test/")
    monkeypatch.setenv("SERVICE_CACHE_SECONDS", "nonsense")
    loaded = config.load()
    assert loaded.domain == "my-app.up.railway.app" and loaded.setup_secret == "a" * 40
    assert loaded.api_base == "https://api.test" and loaded.cache_seconds == config.DEFAULT_CACHE_SECONDS
    assert loaded.sign_in_problems() == []
    monkeypatch.setenv("MCP_DOMAIN", "custom.example.com")
    monkeypatch.setenv("SERVICE_CACHE_SECONDS", "60")
    assert config.load().domain == "custom.example.com" and config.load().cache_seconds == 60


def test_sign_in_problems_name_what_is_missing() -> None:
    problems = make_config(domain="", setup_secret="short").sign_in_problems()
    assert any("MCP_DOMAIN" in p for p in problems) and any("SETUP_SECRET" in p for p in problems)
    assert make_config(setup_secret="a" * 31).sign_in_problems()
    assert make_config(setup_secret="a" * 31 + "!").sign_in_problems()


def test_an_empty_secret_never_matches_an_empty_code(tmp_path: Path) -> None:
    broken = make_config(setup_secret="")
    sign_in = auth.SignIn(broken, oauth.Provider(broken.domain, tmp_path, broken.setup_secret))
    assert sign_in._code_matches("") is False and sign_in._code_matches(" ") is False


def test_railway_requires_a_volume(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DATA_DIR")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "x")
    with pytest.raises(RuntimeError, match="volume"):
        storage.data_dir()
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path))
    assert storage.data_dir() == tmp_path


def test_local_runs_use_a_hidden_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATA_DIR")
    assert storage.data_dir() == Path(".data")


def test_files_are_owner_only_and_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "state.json"
    storage.write_json(path, {"a": 1})
    assert storage.read_json(path) == {"a": 1}
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert not [p for p in path.parent.iterdir() if p.name.startswith(".tmp-")]


def test_missing_or_corrupt_files_read_as_none(tmp_path: Path) -> None:
    assert storage.read_json(tmp_path / "missing.json") is None
    (tmp_path / "bad.json").write_text("{not json")
    assert storage.read_json(tmp_path / "bad.json") is None


def test_failed_write_leaves_no_temp_file(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        storage.write_json(tmp_path / "x.json", {"bad": object()})
    assert list(tmp_path.iterdir()) == []


def test_strip_nulls() -> None:
    assert fmt.strip_nulls({"a": None, "b": {}, "c": [], "d": {"e": None}, "f": 2.0, "g": 1.23456, "h": [None]}) == {
        "f": 2,
        "g": 1.235,
        "h": [None],
    }


def test_shrink_summarises_long_lists() -> None:
    out = fmt.shrink({"series": [[i, i * 2] for i in range(100)], "short": [1, None, 3], "words": ["x"] * 30})
    assert out["series"] == {"count": 100, "note": "long list summarised", "min": 0, "max": 198, "avg": 99}
    assert out["short"] == [1, None, 3]
    assert out["words"] == {"count": 30, "note": "long list summarised"}


def test_unknown_routes_are_404(browser: TestClient) -> None:
    assert browser.get("/.data/oauth.json").status_code == 404
    assert browser.get("/oauth.json").status_code == 404


def test_health_answers_any_host_name(browser: TestClient) -> None:
    """Railway's health check uses its own host name."""
    assert browser.get("/health", headers={"Host": "healthcheck.railway.app"}).text == "ok"
