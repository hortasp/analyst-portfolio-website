import re

from django.conf import settings
from django.db import connection
from django.utils import translation

from .models import SearchDocument
from .registry import KINDS, kind_for_model, visible_kinds


def _tags(obj):
    tags = list(obj.tags.all()) if hasattr(obj, "tags") else []
    return tags


def index_object(obj):
    kind = kind_for_model(type(obj))
    if kind is None or obj.pk is None:
        return
    if not obj.is_public():
        SearchDocument.objects.filter(kind=kind.key, object_id=obj.pk).delete()
        return
    tags = _tags(obj)
    original_language = obj.get_current_language()
    try:
        _index_languages(obj, kind, tags)
    finally:
        obj.set_current_language(original_language)


def _index_languages(obj, kind, tags):
    for lang in settings.SITE_LANGUAGES:
        with translation.override(lang):
            obj.set_current_language(lang)
            data = obj.search_document()
            if not data.get("title"):
                continue
            tag_names = " ".join(
                t.safe_translation_getter("name", language_code=lang, any_language=True) or t.slug
                for t in tags
            )
            SearchDocument.objects.update_or_create(
                kind=kind.key,
                object_id=obj.pk,
                language=lang,
                defaults={
                    "slug": obj.slug,
                    "title": data["title"][:300],
                    "summary": data.get("summary") or "",
                    "body": data.get("body") or "",
                    "tag_slugs": " " + " ".join(t.slug for t in tags) + " ",
                    "tag_names": tag_names,
                    "url": obj.get_absolute_url(),
                },
            )


def remove_object(obj):
    kind = kind_for_model(type(obj))
    if kind:
        SearchDocument.objects.filter(kind=kind.key, object_id=obj.pk).delete()


def rebuild_index() -> int:
    SearchDocument.objects.all().delete()
    for kind in KINDS.values():
        for obj in kind.model.objects.filter(published=True).prefetch_related("tags"):
            index_object(obj)
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO search_fts(search_fts) VALUES('rebuild')")
    return SearchDocument.objects.count()


_TOKEN = re.compile(r"[\w][\w\-\.]*", re.UNICODE)


def fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 query: every token must match (prefix match)."""
    tokens = [t.replace('"', "") for t in _TOKEN.findall(text or "")][:12]
    return " ".join(f'"{t}"*' for t in tokens if t)


def search(query: str = "", language: str | None = None, kinds=None, tags=None, limit: int = 30):
    """Return SearchDocument rows ranked by BM25 (or by kind order when no text query)."""
    language = language or translation.get_language() or settings.LANGUAGE_CODE
    allowed = set(visible_kinds())
    kinds = [k for k in (kinds or allowed) if k in allowed]
    if not kinds:
        return []
    qs = SearchDocument.objects.filter(language=language, kind__in=kinds)
    for tag in tags or []:
        qs = qs.filter(tag_slugs__contains=f" {tag} ")
    match = fts_query(query)
    if not match:
        if not tags:
            return []
        return list(qs.order_by("kind", "title")[:limit])
    ids = list(qs.values_list("id", flat=True))
    if not ids:
        return []
    placeholders = ",".join(["%s"] * len(ids))
    # placeholders are only "%s" repeated from trusted integer ids
    sql = (  # noqa: S608
        "SELECT rowid, snippet(search_fts, 2, '[[', ']]', ' … ', 24) FROM search_fts "
        f"WHERE search_fts MATCH %s AND rowid IN ({placeholders}) "
        "ORDER BY bm25(search_fts, 10.0, 4.0, 1.0, 6.0) LIMIT %s"
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, [match, *ids, limit])
        rows = cursor.fetchall()
    docs = SearchDocument.objects.in_bulk([r[0] for r in rows])
    results = []
    for rowid, snippet in rows:
        doc = docs.get(rowid)
        if doc:
            doc.snippet = snippet
            results.append(doc)
    return results
