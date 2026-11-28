"""Settings from environment variables.

A missing setting disables a feature instead of crashing the server, so /health stays up while you are
still filling in variables on Railway. Nothing here is logged or returned to a client.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

# 32+ URL-safe characters is ~190 bits of entropy: not guessable, so no attempt limit is needed.
SECRET_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,}")
DEFAULT_CACHE_SECONDS = 300
MIN_CACHE_SECONDS = 0


@dataclass(frozen=True)
class Config:
    name: str
    domain: str
    setup_secret: str
    # REPLACE: settings for the service this server wraps.
    api_base: str
    api_key: str
    cache_seconds: int

    def sign_in_problems(self) -> list[str]:
        """Why Claude can't connect yet. While this is non-empty, the MCP endpoint is not served at all."""
        problems = []
        if not self.domain:
            problems.append("MCP_DOMAIN or RAILWAY_PUBLIC_DOMAIN is not set")
        if not SECRET_PATTERN.fullmatch(self.setup_secret):
            problems.append("SETUP_SECRET must be at least 32 characters of A-Z a-z 0-9 _ -")
        return problems


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


def _seconds(value: str, default: int, minimum: int) -> int:
    return max(minimum, int(value)) if value.isdigit() else default


def load() -> Config:
    return Config(
        name=_env("MCP_NAME", "mcp-template"),
        domain=_env("MCP_DOMAIN", _env("RAILWAY_PUBLIC_DOMAIN")).lower(),
        setup_secret=_env("SETUP_SECRET"),
        api_base=_env("SERVICE_API_BASE").rstrip("/"),
        api_key=_env("SERVICE_API_KEY"),
        cache_seconds=_seconds(_env("SERVICE_CACHE_SECONDS"), DEFAULT_CACHE_SECONDS, MIN_CACHE_SECONDS),
    )
