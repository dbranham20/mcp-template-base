"""How the service client talks to the outside world."""

from __future__ import annotations

from typing import Any

import pytest
import requests

import client as api
from conftest import API_KEY, FakeService, make_config


def make(service: FakeService, **changes: Any) -> api.ApiClient:
    now = [1000.0]
    made = api.ApiClient(make_config(**changes), http=service, clock=lambda: now[0])
    made.now = now  # type: ignore[attr-defined]
    return made


def test_every_request_has_a_timeout_and_key_stays_out_of_the_url(service: FakeService) -> None:
    make(service).item("abc")
    sent = service.calls[0]
    assert sent["timeout"] == api.TIMEOUT
    assert API_KEY not in sent["url"] and API_KEY not in str(sent.get("params"))
    assert sent["headers"]["Authorization"] == f"Bearer {API_KEY}"


@pytest.mark.parametrize("bad", ["", "../x", "a/b", "a?b=c", "a b", "x" * 65, "%2e%2e"])
def test_path_values_are_validated(service: FakeService, bad: str) -> None:
    with pytest.raises(api.ServiceError):
        make(service).item(bad)
    assert not service.calls


def test_reads_are_cached_until_they_expire(service: FakeService) -> None:
    c = make(service)
    c.item("abc")
    c.item("abc")
    assert len(service.calls) == 1
    c.now[0] += 301  # type: ignore[attr-defined]
    c.item("abc")
    assert len(service.calls) == 2


def test_cache_can_be_switched_off(service: FakeService) -> None:
    c = make(service, cache_seconds=0)
    c.item("abc")
    c.item("abc")
    assert len(service.calls) == 2


def test_cache_size_is_capped(service: FakeService, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "CACHE_MAX", 3)
    c = make(service)
    for i in range(10):
        c.item(f"id{i}")
    assert len(c._cache) == 3


@pytest.mark.parametrize("status", [401, 403, 404, 429, 500, 503])
def test_errors_never_echo_the_response_body(service: FakeService, status: int) -> None:
    service.status = status
    with pytest.raises(api.ServiceError) as caught:
        make(service).item("abc")
    assert f"HTTP {status}" in str(caught.value)
    assert "secret body" not in str(caught.value) and API_KEY not in str(caught.value)


def test_network_errors_hide_the_url(service: FakeService) -> None:
    service.error = requests.ConnectionError(f"failed to reach https://api.test/items/abc?key={API_KEY}")
    with pytest.raises(api.ServiceError) as caught:
        make(service).item("abc")
    assert str(caught.value) == "Could not reach the service."


def test_non_json_response(service: FakeService) -> None:
    service.raise_json = True
    with pytest.raises(api.ServiceError, match="isn't JSON"):
        make(service).item("abc")


@pytest.mark.parametrize("changes", [{"api_base": ""}, {"api_key": ""}])
def test_unconfigured_service_explains_itself(service: FakeService, changes: dict[str, str]) -> None:
    with pytest.raises(api.ServiceError, match="isn't configured"):
        make(service, **changes).item("abc")
    assert not service.calls


def test_only_get_is_used(service: FakeService) -> None:
    """The fake has no post/put/delete; this fails loudly if a write method is ever called."""
    make(service).item("abc")
    assert not any(hasattr(service, verb) for verb in ("post", "put", "patch", "delete"))
