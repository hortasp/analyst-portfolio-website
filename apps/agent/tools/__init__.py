import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

TOOL_NAME = re.compile(r"[^a-zA-Z0-9_-]")


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    handler: Callable[..., Any]
    group: str = "site"
    meta: dict = field(default_factory=dict)

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def safe_tool_name(name: str) -> str:
    return TOOL_NAME.sub("_", name)[:64]


def to_json(value, limit: int = 12_000) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) > limit:
        text = text[:limit] + "… [truncated]"
    return text


def build_tools() -> dict[str, Tool]:
    from apps.agent.connectors import connector_tools

    from .project import project_tools
    from .site import site_tools

    tools = {t.name: t for t in site_tools()}
    for tool in project_tools():
        tools.setdefault(tool.name, tool)
    for tool in connector_tools():
        tools.setdefault(tool.name, tool)
    return tools
