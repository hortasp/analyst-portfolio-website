"""INE (Instituto Nacional de Estadística) Tempus JSON API. No key required.

Docs: https://www.ine.es/dyngs/DAB/index.htm?cid=1099
"""

import unicodedata
from datetime import UTC, datetime

from apps.agent.tools import Tool

from . import Connector

API = "https://servicios.ine.es/wstempus/js/{lang}"


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return text.lower()


def _matches(name: str, query: str) -> bool:
    words = _norm(query).split()
    target = _norm(name)
    return all(w in target for w in words)


def _period(point: dict) -> str:
    stamp = point.get("Fecha")
    if isinstance(stamp, int | float):
        return datetime.fromtimestamp(stamp / 1000, tz=UTC).strftime("%Y-%m")
    return str(point.get("Anyo", ""))


def _series(item: dict) -> dict:
    data = sorted(item.get("Data") or [], key=lambda p: p.get("Fecha") or 0)
    return {
        "code": item.get("COD"),
        "name": (item.get("Nombre") or "").strip(),
        "points": [{"period": _period(p), "value": p.get("Valor")} for p in data],
        "url": f"https://www.ine.es/consul/serie.do?s={item.get('COD')}",
    }


class INEConnector(Connector):
    key = "ine"
    label = "INE"
    default_description = (
        "Official statistics of Spain: employment (EPA), prices (IPC), GDP, population…"
    )

    def url(self, path: str) -> str:
        return f"{API.format(lang='ES')}/{path}"

    def search_operations(self, query: str = ""):
        operations = self.fetch_json("GET", self.url("OPERACIONES_DISPONIBLES"))
        found = [
            {"id": o.get("Id"), "code": o.get("Codigo"), "name": o.get("Nombre")}
            for o in operations
            if not query
            or _matches(o.get("Nombre", ""), query)
            or _norm(query) == _norm(o.get("Codigo", ""))
        ]
        return {"operations": found[:25], "total": len(found)}

    def list_tables(self, operation: str, query: str = ""):
        tables = self.fetch_json("GET", self.url(f"TABLAS_OPERACION/{operation}"), timeout=45)
        found = [
            {
                "table_id": t.get("Id"),
                "name": t.get("Nombre"),
                "url": f"https://www.ine.es/jaxiT3/Tabla.htm?t={t.get('Id')}",
            }
            for t in tables
            if not query or _matches(t.get("Nombre", ""), query)
        ]
        return {"tables": found[:30], "total": len(found)}

    def get_table_data(self, table_id: str, series_filter: str = "", last_n: int = 12):
        last_n = max(1, min(int(last_n or 12), 60))
        data = self.fetch_json(
            "GET", self.url(f"DATOS_TABLA/{table_id}"), params={"nult": last_n}, timeout=45
        )
        items = [
            i for i in data if not series_filter or _matches(i.get("Nombre", ""), series_filter)
        ]
        return {
            "table_id": table_id,
            "matching_series": len(items),
            "series": [_series(i) for i in items[:10]],
            "note": "Only the first 10 matching series are returned; refine series_filter."
            if len(items) > 10
            else "",
            "url": f"https://www.ine.es/jaxiT3/Tabla.htm?t={table_id}",
        }

    def get_series(self, series_code: str, last_n: int = 24):
        last_n = max(1, min(int(last_n or 24), 120))
        item = self.fetch_json(
            "GET", self.url(f"DATOS_SERIE/{series_code}"), params={"nult": last_n}
        )
        return _series(item)

    def tools(self):
        return [
            Tool(
                self.tool_name("search_operations"),
                self.describe(
                    "Find INE statistical operations by keyword (e.g. 'paro', "
                    "'precios', 'población'). Returns operation ids/codes."
                ),
                {"type": "object", "properties": {"query": {"type": "string"}}},
                self.search_operations,
            ),
            Tool(
                self.tool_name("list_tables"),
                self.describe("List the tables of an INE operation (id or code such as 'EPA')."),
                {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "query": {
                            "type": "string",
                            "description": "Optional words to filter table names.",
                        },
                    },
                    "required": ["operation"],
                },
                self.list_tables,
            ),
            Tool(
                self.tool_name("get_table_data"),
                self.describe(
                    "Get the latest values of an INE table, filtered by words in the "
                    "series name (e.g. 'Total Nacional Ambos sexos')."
                ),
                {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "string"},
                        "series_filter": {"type": "string"},
                        "last_n": {"type": "integer", "maximum": 60},
                    },
                    "required": ["table_id"],
                },
                self.get_table_data,
            ),
            Tool(
                self.tool_name("get_series"),
                self.describe("Get the latest values of one INE series by code (e.g. 'EPA815')."),
                {
                    "type": "object",
                    "properties": {
                        "series_code": {"type": "string"},
                        "last_n": {"type": "integer", "maximum": 120},
                    },
                    "required": ["series_code"],
                },
                self.get_series,
            ),
        ]
