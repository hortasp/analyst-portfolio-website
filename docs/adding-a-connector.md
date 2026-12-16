# Adding a data connector

Built-in connectors live in `apps/agent/connectors/`. Each one subclasses `Connector` and returns a list of `Tool` objects.

```python
# apps/agent/connectors/my_source.py
from apps.agent.tools import Tool
from . import Connector


class MyConnector(Connector):
    key = "mysource"
    label = "My Source"
    default_description = "…"

    def tools(self):
        return [
            Tool(
                name=self.tool_name("search"),
                description=self.describe("Search …"),
                parameters={
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
                handler=self.search,
            )
        ]

    def search(self, query: str):
        data = self.fetch_json("GET", "https://api.example.com/search", params={"q": query})
        return data
```

Register it in `apps/agent/connectors/__init__.py` `registry()`, add a choice on `DataSource.CONNECTOR_CHOICES`, then create a **Data source** row in the admin with `kind=builtin` and your connector key.

For third-party MCP servers, create a data source with `kind=mcp_remote` and the Streamable HTTP URL — no code change required (optional dependency group `mcp`).
