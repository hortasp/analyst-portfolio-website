"""Data source connectors. Each enabled DataSource contributes tools to the agent."""

import hashlib
import json
import logging
from datetime import timedelta

import httpx
from django.utils import timezone

logger = logging.getLogger(__name__)

USER_AGENT = "analyst-portfolio-website/0.1"


class Connector:
    key = ""
    label = ""
    default_description = ""

    def __init__(self, source):
        self.source = source

    def tools(self) -> list:
        raise NotImplementedError

    def tool_name(self, name: str) -> str:
        from apps.agent.tools import safe_tool_name

        return safe_tool_name(f"{self.source.slug}_{name}")

    def describe(self, text: str) -> str:
        extra = self.source.description.strip()
        return f"[{self.source.name}] {text}" + (f" {extra}" if extra else "")

    def fetch_json(self, method: str, url: str, *, params=None, body=None, timeout=30):
        """HTTP request with a database-backed cache (DataSource.cache_ttl)."""
        from apps.agent.models import ToolCache

        key = hashlib.sha256(
            json.dumps([method, url, params, body], sort_keys=True, default=str).encode()
        ).hexdigest()
        now = timezone.now()
        cached = ToolCache.objects.filter(key=key, expires_at__gt=now).first()
        if cached:
            return cached.value
        response = httpx.request(
            method,
            url,
            params=params,
            json=body,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )
        response.raise_for_status()
        value = response.json()
        if self.source.cache_ttl:
            ToolCache.objects.update_or_create(
                key=key,
                defaults={
                    "value": value,
                    "expires_at": now + timedelta(seconds=self.source.cache_ttl),
                },
            )
        return value


def registry() -> dict[str, type[Connector]]:
    from .cis import CISConnector
    from .datosgob import DatosGobConnector
    from .ine import INEConnector

    return {c.key: c for c in (CISConnector, INEConnector, DatosGobConnector)}


def connector_for(source) -> Connector | None:
    if source.kind == "mcp_remote":
        from .mcp_remote import MCPRemoteConnector

        return MCPRemoteConnector(source)
    cls = registry().get(source.connector)
    return cls(source) if cls else None


def connector_tools() -> list:
    from apps.agent.models import DataSource

    tools = []
    for source in DataSource.objects.filter(enabled=True):
        connector = connector_for(source)
        if connector is None:
            continue
        try:
            for tool in connector.tools():
                tool.group = "data"
                tool.meta["source"] = source.name
                tools.append(tool)
        except Exception:
            logger.exception("Data source %s is unavailable", source.slug)
    return tools


def enabled_source_summary() -> str:
    from apps.agent.models import DataSource

    names = [s.name for s in DataSource.objects.filter(enabled=True)]
    return ", ".join(names) if names else "none enabled"
