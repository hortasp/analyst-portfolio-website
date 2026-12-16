"""CIS (Centro de Investigaciones Sociológicas) public open-data API. No key required.

Docs: https://www.cis.es/o/opendata/docs
"""

import re

from apps.agent.tools import Tool

from . import Connector

API = "https://www.cis.es/o/opendata/v1.0"
SERIES_DATA = "https://www.cis.es/ws/v2/api/cis/serie/{erc}"


def _date_filter(date_from: str | None, date_to: str | None) -> str | None:
    parts = []
    if date_from:
        parts.append(f"datePublished ge {date_from[:10]}T00:00:00Z")
    if date_to:
        parts.append(f"datePublished lt {date_to[:10]}T00:00:00Z")
    return " and ".join(parts) or None


def _number(value):
    if value is None:
        return None
    text = str(value).strip().strip("()").replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text or "").replace("&nbsp;", " ").strip()


class CISConnector(Connector):
    key = "cis"
    label = "CIS"
    default_description = "Spanish public-opinion surveys (barómetros), questions and time series."

    def search(
        self,
        resource: str,
        query: str,
        fields: list[str],
        page_size: int = 10,
        date_from=None,
        date_to=None,
        sort=None,
    ):
        body = {
            "search": query or "",
            "pageSize": max(1, min(int(page_size or 10), 20)),
            "fields": fields,
        }
        filt = _date_filter(date_from, date_to)
        if filt:
            body["filter"] = filt
        if sort:
            body["sort"] = sort
        return self.fetch_json("POST", f"{API}/{resource}/search", body=body)

    def search_surveys(
        self,
        query: str = "",
        date_from: str | None = None,
        date_to: str | None = None,
        page_size: int = 10,
    ):
        data = self.search(
            "surveys",
            query,
            ["code", "title", "datePublished", "summary", "sampleSize", "surveyURL"],
            page_size,
            date_from,
            date_to,
            sort="datePublished:desc",
        )
        return {
            "total": data.get("totalCount"),
            "surveys": [
                {
                    "code": s.get("code"),
                    "title": s.get("title"),
                    "date": s.get("datePublished"),
                    "sample_size": s.get("sampleSize"),
                    "summary": (s.get("summary") or "")[:300],
                    "url": s.get("surveyURL"),
                }
                for s in data.get("surveys", [])
            ],
        }

    def search_questions(self, query: str, page_size: int = 10):
        data = self.search("questions", query, ["code", "title", "text"], page_size)
        return {
            "total": data.get("totalCount"),
            "questions": [
                {
                    "code": q.get("code"),
                    "title": q.get("title"),
                    "text": (q.get("text") or "")[:300],
                }
                for q in data.get("questions", [])
            ],
        }

    def search_series(self, query: str, page_size: int = 10):
        data = self.search(
            "series",
            query,
            [
                "code",
                "title",
                "question",
                "dateStart",
                "dateEnd",
                "points",
                "seriesURL",
                "dataURL",
                "sample",
            ],
            page_size,
        )
        results = []
        for s in data.get("series", []):
            erc = (s.get("dataURL") or "").rstrip("/").rsplit("/", 1)[-1]
            results.append(
                {
                    "series_id": erc,
                    "code": s.get("code"),
                    "title": s.get("title"),
                    "question": (s.get("question") or "")[:300],
                    "points": s.get("points"),
                    "from": (s.get("dateStart") or "")[:10],
                    "to": (s.get("dateEnd") or "")[:10],
                    "sample": s.get("sample"),
                    "url": s.get("seriesURL"),
                }
            )
        return {"total": data.get("totalCount"), "series": results}

    def get_series_data(self, series_id: str, last_n: int = 24):
        series_id = re.sub(r"\D", "", str(series_id))
        if not series_id:
            return {"error": "series_id must be the numeric id returned by search_series."}
        data = self.fetch_json("GET", SERIES_DATA.format(erc=series_id))
        sheet = (data or {}).get("ficha") or {}
        categories = sheet.get("filas") or []
        points = (sheet.get("serie_temporal") or [])[-max(1, min(int(last_n or 24), 120)) :]
        labels = [p.get("fecha") for p in points]
        series = []
        for index, category in enumerate(categories):
            if category.strip() in {"(N)", "N"}:
                continue
            values = [
                _number((p.get("datos") or [None] * (index + 1))[index])
                if index < len(p.get("datos") or [])
                else None
                for p in points
            ]
            series.append({"name": category, "data": values})
        return {
            "title": (sheet.get("titulo") or "").strip(),
            "question": _strip_html(sheet.get("pregunta")),
            "sample": sheet.get("muestra"),
            "unit": "% of respondents",
            "x": labels,
            "series": series,
            "source": "CIS",
            "url": f"https://www.cis.es/ws/v2/api/cis/serie/{series_id}",
        }

    def tools(self):
        date = {"type": "string", "description": "YYYY-MM-DD"}
        return [
            Tool(
                self.tool_name("search_surveys"),
                self.describe(
                    "Search CIS surveys/studies (e.g. 'barómetro', 'vivienda'). "
                    "Lucene syntax: quotes for phrases, * for prefix."
                ),
                {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "date_from": date,
                        "date_to": date,
                        "page_size": {"type": "integer", "maximum": 20},
                    },
                },
                self.search_surveys,
            ),
            Tool(
                self.tool_name("search_questions"),
                self.describe("Search individual CIS survey questions by wording."),
                {
                    "type": "object",
                    "properties": {"query": {"type": "string"}, "page_size": {"type": "integer"}},
                    "required": ["query"],
                },
                self.search_questions,
            ),
            Tool(
                self.tool_name("search_series"),
                self.describe(
                    "Search CIS longitudinal time series (same question across waves). "
                    "Returns series_id for get_series_data."
                ),
                {
                    "type": "object",
                    "properties": {"query": {"type": "string"}, "page_size": {"type": "integer"}},
                    "required": ["query"],
                },
                self.search_series,
            ),
            Tool(
                self.tool_name("get_series_data"),
                self.describe(
                    "Get the values of a CIS time series (percent per answer "
                    "category per wave), ready to chart."
                ),
                {
                    "type": "object",
                    "properties": {
                        "series_id": {"type": "string"},
                        "last_n": {
                            "type": "integer",
                            "description": "Most recent waves to return.",
                        },
                    },
                    "required": ["series_id"],
                },
                self.get_series_data,
            ),
        ]
