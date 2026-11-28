"""Read-only MCP server template for Railway, with OAuth so only you can connect from Claude.

REPLACE the example tools with ones for your service. Keep every tool async, read-only and annotated
with READ_ONLY (tests/test_tools.py checks this).
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import Any

import uvicorn
from anyio import to_thread
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

import auth
import client as api
import config as settings
import fmt
import limits
import oauth
import storage

log = logging.getLogger("mcp-template")
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)


async def health(_: Request) -> Response:
    """For Railway's health check. Reveals nothing."""
    return PlainTextResponse("ok")


def build_mcp(config: settings.Config, service: api.ApiClient, provider: oauth.Provider) -> FastMCP:
    mcp = FastMCP(
        config.name,
        host="0.0.0.0",  # noqa: S104 - Railway routes traffic to the container; auth protects the endpoint
        streamable_http_path="/mcp",
        stateless_http=True,
        log_level="WARNING",  # INFO logging can include request details
        auth_server_provider=provider,
        auth=AuthSettings(
            issuer_url=f"https://{config.domain}",  # type: ignore[arg-type]
            resource_server_url=f"https://{config.domain}/mcp",  # type: ignore[arg-type]
            required_scopes=[oauth.SCOPE],
            client_registration_options=ClientRegistrationOptions(
                enabled=True, valid_scopes=[oauth.SCOPE], default_scopes=[oauth.SCOPE]
            ),
            # This server only accepts tokens it issued itself, for itself.
            validate_token_resource=False,
        ),
        # Reject requests addressed to any other host name (DNS rebinding).
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[config.domain],
            allowed_origins=[f"https://{config.domain}"],
        ),
    )
    sign_in = auth.SignIn(config, provider)
    mcp.custom_route("/health", methods=["GET"])(health)
    mcp.custom_route("/connect", methods=["GET", "POST"])(sign_in.connect)

    # ------------------------------------------------------------------ tools (REPLACE)

    @mcp.tool(annotations=READ_ONLY)
    async def server_status() -> dict[str, Any]:
        """Check the connection works. Returns the server's name, the time in UTC, and whether the
        service it wraps is configured."""
        return {
            "server": config.name,
            "time_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "service_configured": bool(config.api_base and config.api_key),
        }

    @mcp.tool(annotations=READ_ONLY)
    async def get_item(item_id: str) -> dict[str, Any]:
        """Example read from the wrapped service. item_id is 1-64 characters of letters, digits, _ or -."""
        data = await to_thread.run_sync(service.item, item_id)  # blocking HTTP stays off the event loop
        return {"item": fmt.shrink(data)}

    return mcp


def create_app(config: settings.Config | None = None, http: Any = None) -> Starlette:
    config = config or settings.load()
    problems = config.sign_in_problems()
    if problems:
        # Without a domain and setup secret nobody can sign in, so the MCP endpoint is not served at all.
        log.warning("MCP endpoint disabled: %s", "; ".join(problems))
        app = Starlette(routes=[Route("/health", health)])
    else:
        provider = oauth.Provider(config.domain, storage.data_dir(), config.setup_secret)
        app = build_mcp(config, api.ApiClient(config, http=http), provider).streamable_http_app()
    app.add_middleware(limits.BodyLimit)
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # No access log: request paths and queries can carry one-time codes.
    uvicorn.run(
        create_app(),
        host="0.0.0.0",  # noqa: S104 - see build_mcp
        port=int(os.environ.get("PORT", "8000")),
        log_level="warning",
        access_log=False,
    )
