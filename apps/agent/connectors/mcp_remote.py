"""Expose the tools of a remote MCP server (Streamable HTTP) to the agent.

Requires the optional dependency: `uv sync --extra mcp`.
"""

import asyncio
import os
import time

from apps.agent.tools import Tool

from . import Connector

_TOOL_CACHE: dict[str, tuple[float, list]] = {}
LIST_TTL = 600


class MCPRemoteConnector(Connector):
    key = "mcp_remote"

    def _headers(self):
        env_name = self.source.auth_header_env
        value = os.environ.get(env_name, "") if env_name else ""
        return {"Authorization": value} if value else None

    async def _session_call(self, func):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        from mcp.shared._httpx_utils import create_mcp_http_client

        async with create_mcp_http_client(headers=self._headers()) as http_client:
            async with streamable_http_client(
                self.source.mcp_url, http_client=http_client
            ) as streams:
                read, write = streams[0], streams[1]
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await func(session)

    def _run(self, func):
        return asyncio.run(asyncio.wait_for(self._session_call(func), timeout=60))

    def remote_tools(self):
        cached = _TOOL_CACHE.get(self.source.mcp_url)
        if cached and time.monotonic() - cached[0] < LIST_TTL:
            return cached[1]

        async def list_tools(session):
            return (await session.list_tools()).tools

        tools = self._run(list_tools)
        _TOOL_CACHE[self.source.mcp_url] = (time.monotonic(), tools)
        return tools

    def call(self, remote_name: str, arguments: dict):
        async def call_tool(session):
            return await session.call_tool(remote_name, arguments or {})

        result = self._run(call_tool)
        texts = [getattr(c, "text", "") for c in (result.content or []) if getattr(c, "text", "")]
        structured = getattr(result, "structuredContent", None)
        return {
            "is_error": bool(getattr(result, "isError", False)),
            "content": structured if structured else "\n".join(texts),
        }

    def tools(self):
        if not self.source.mcp_url:
            return []
        out = []
        for remote in self.remote_tools():
            schema = remote.inputSchema or {"type": "object", "properties": {}}
            out.append(
                Tool(
                    self.tool_name(remote.name),
                    self.describe(remote.description or remote.name)[:1000],
                    schema,
                    lambda _name=remote.name, **kwargs: self.call(_name, kwargs),
                )
            )
        return out
