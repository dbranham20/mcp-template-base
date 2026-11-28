"""Rules every tool must follow, plus end-to-end calls through the MCP endpoint."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

import client as api
import oauth
import server
import storage
from conftest import Reply, call, make_config, tokens


def make_mcp(http: Any = None, **changes: Any) -> FastMCP:
    config = make_config(**changes)
    provider = oauth.Provider(config.domain, storage.data_dir(), config.setup_secret)
    return server.build_mcp(config, api.ApiClient(config, http=http), provider)


def registered_tools() -> list[Any]:
    return list(make_mcp()._tool_manager.list_tools())


def test_every_tool_is_async() -> None:
    """Sync tools run on the event loop and stall every other request, including /health."""
    for tool in registered_tools():
        assert tool.is_async, f"{tool.name} must be `async def`; wrap blocking calls in to_thread.run_sync"


def test_every_tool_is_marked_read_only() -> None:
    for tool in registered_tools():
        assert tool.annotations == server.READ_ONLY, f"{tool.name} must use annotations=READ_ONLY"


def test_every_tool_has_a_description() -> None:
    for tool in registered_tools():
        assert tool.description and len(tool.description) >= 20, f"{tool.name} needs a docstring for the model"


def result(reply: Any) -> dict[str, Any]:
    assert reply.status_code == 200, reply.text
    if reply.headers["content-type"].startswith("application/json"):
        body = reply.json()
    else:
        body = json.loads(reply.text.split("data: ", 1)[1])
    out: dict[str, Any] = body["result"]
    return out


def use_tool(browser: TestClient, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    issued = tokens(browser)
    return result(call(browser, issued["access_token"], "tools/call", {"name": name, "arguments": arguments}))


def test_server_status_tool(browser: TestClient) -> None:
    content = use_tool(browser, "server_status", {})["structuredContent"]
    assert content["server"] == "test-mcp" and content["service_configured"] is True


def test_get_item_tool_trims_the_response(browser: TestClient, service: Any) -> None:
    out = use_tool(browser, "get_item", {"item_id": "abc"})
    assert out["structuredContent"] == {"item": {"id": "abc", "name": "Thing"}}
    assert service.calls[-1]["url"] == "https://api.test/items/abc"


def test_bad_ids_never_reach_the_service(browser: TestClient, service: Any) -> None:
    out = use_tool(browser, "get_item", {"item_id": "../admin"})
    assert out["isError"] is True and not service.calls


def test_service_errors_reach_the_model_without_secrets(browser: TestClient, service: Any) -> None:
    service.status = 500
    out = use_tool(browser, "get_item", {"item_id": "x"})
    text = json.dumps(out)
    assert out["isError"] is True and "HTTP 500" in text
    assert "test-api-key-123" not in text and "secret body" not in text


def test_tools_do_not_block_each_other() -> None:
    """Two slow calls should overlap, proving blocking work is off the event loop."""

    class Slow:
        def get(self, url: str, **_: Any) -> Reply:
            time.sleep(0.3)
            return Reply(200, {"ok": True})

    mcp = make_mcp(http=Slow(), cache_seconds=0)

    async def both() -> float:
        start = time.perf_counter()
        await asyncio.gather(mcp.call_tool("get_item", {"item_id": "a"}), mcp.call_tool("get_item", {"item_id": "b"}))
        return time.perf_counter() - start

    assert asyncio.run(both()) < 0.55
