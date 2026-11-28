"""HTTP client for the service this server wraps. REPLACE the example endpoint with the real API.

Rules this module follows (see CLAUDE.md): every request has a timeout, only GET is used, error messages
never contain response bodies, URLs or credentials, and reads are cached so a chatty model can't run up
rate limits or bills.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from typing import Any

import requests

from config import Config

TIMEOUT = 30
CACHE_MAX = 256
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class ServiceError(Exception):
    """Raised with a message that is safe to show the user. Never put secrets or raw bodies in it."""


def safe_id(value: str, what: str = "id") -> str:
    """Validate anything that goes into a URL path, so a model can't inject '../' or query strings."""
    if not _ID.fullmatch(value or ""):
        raise ServiceError(f"{what} must be 1-64 characters of A-Z a-z 0-9 _ -")
    return value


class ApiClient:
    def __init__(self, config: Config, http: Any = None, clock: Callable[[], float] = time.time):
        self.config = config
        self.http = http or requests.Session()
        self.clock = clock
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[float, Any]] = {}

    def _headers(self) -> dict[str, str]:
        # REPLACE: whatever auth the real API uses. Keep credentials in headers, never in the URL.
        return {"Accept": "application/json", "Authorization": f"Bearer {self.config.api_key}"}

    def get_json(self, path: str, params: dict[str, str] | None = None) -> Any:
        if not self.config.api_base or not self.config.api_key:
            raise ServiceError("This server isn't configured yet: set SERVICE_API_BASE and SERVICE_API_KEY.")
        key = (path, tuple(sorted((params or {}).items())))
        now = self.clock()
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] > now:
                return hit[1]
        try:
            response = self.http.get(
                f"{self.config.api_base}{path}", params=params, headers=self._headers(), timeout=TIMEOUT
            )
        except requests.RequestException as exc:
            # The exception text can include the full URL; don't pass it on.
            raise ServiceError("Could not reach the service.") from exc
        if not response.ok:
            raise ServiceError(_explain(response.status_code))
        try:
            data = response.json()
        except ValueError as exc:
            raise ServiceError("The service returned something that isn't JSON.") from exc
        if self.config.cache_seconds > 0:
            with self._lock:
                if len(self._cache) >= CACHE_MAX:
                    self._cache.pop(min(self._cache, key=lambda k: self._cache[k][0]))
                self._cache[key] = (now + self.config.cache_seconds, data)
        return data

    # REPLACE: one method per endpoint the tools need.
    def item(self, item_id: str) -> Any:
        return self.get_json(f"/items/{safe_id(item_id, 'item_id')}")


def _explain(status: int) -> str:
    reason = {
        401: "The service rejected the API key. Check SERVICE_API_KEY.",
        403: "The API key isn't allowed to read this.",
        404: "Not found.",
        429: "Rate limit reached. Try again later.",
    }.get(status, "The service returned an error.")
    return f"{reason} (HTTP {status})"
