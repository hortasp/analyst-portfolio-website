"""datos.gob.es, Spain's national open-data catalogue (linked-data API). No key required.

Docs: https://datos.gob.es/es/apidata
"""

from urllib.parse import quote

from apps.agent.tools import Tool

from . import Connector

API = "https://datos.gob.es/apidata/catalog"


def _text(value, lang="es"):
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get("_lang") == lang:
                return item.get("_value", "")
        value = value[0] if value else ""
    if isinstance(value, dict):
        return value.get("_value", "")
    return str(value or "")


def _distributions(value):
    items = value if isinstance(value, list) else [value] if value else []
    out = []
    for item in items[:8]:
        if not isinstance(item, dict):
            continue
        fmt = item.get("format")
        if isinstance(fmt, dict):
            fmt = fmt.get("value") or fmt.get("_value")
        out.append({"format": fmt, "url": item.get("accessURL"), "title": _text(item.get("title"))})
    return out


class DatosGobConnector(Connector):
    key = "datosgob"
    label = "datos.gob.es"
    default_description = "National catalogue of Spanish public-sector datasets."

    def search_datasets(self, query: str, page_size: int = 8):
        page_size = max(1, min(int(page_size or 8), 15))
        data = self.fetch_json(
            "GET",
            f"{API}/dataset/title/{quote(query)}.json",
            params={"_pageSize": page_size, "_sort": "-modified"},
        )
        items = (data.get("result") or {}).get("items") or []
        return {
            "datasets": [
                {
                    "title": _text(i.get("title")),
                    "description": _text(i.get("description"))[:300],
                    "publisher": (i.get("publisher") or "").rsplit("/", 1)[-1],
                    "modified": i.get("modified"),
                    "url": i.get("_about"),
                    "distributions": _distributions(i.get("distribution")),
                }
                for i in items
            ]
        }

    def tools(self):
        return [
            Tool(
                self.tool_name("search_datasets"),
                self.describe(
                    "Search the datos.gob.es catalogue by words in the dataset title. "
                    "Returns metadata and download links, not values. Use it when no "
                    "specialised source covers the topic."
                ),
                {
                    "type": "object",
                    "properties": {"query": {"type": "string"}, "page_size": {"type": "integer"}},
                    "required": ["query"],
                },
                self.search_datasets,
            ),
        ]
