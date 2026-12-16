from itertools import groupby

from django.shortcuts import render

from apps.core.models import Tag

from .index import search
from .registry import KINDS, visible_kinds


def search_view(request):
    query = request.GET.get("q", "").strip()[:200]
    tags = [t for t in request.GET.getlist("tag") if t][:5]
    kind = request.GET.get("kind", "")
    kinds = [kind] if kind in KINDS else None
    results = search(query, kinds=kinds, tags=tags, limit=60) if (query or tags) else []
    order = list(KINDS)
    results.sort(key=lambda d: order.index(d.kind))
    groups = [(KINDS[k].label, list(items)) for k, items in groupby(results, key=lambda d: d.kind)]
    context = {
        "query": query,
        "groups": groups,
        "count": len(results),
        "active_tags": Tag.objects.filter(slug__in=tags),
        "kinds": [KINDS[k] for k in visible_kinds()],
        "active_kind": kind,
    }
    template = "search/_results.html" if request.headers.get("HX-Request") else "search/search.html"
    return render(request, template, context)
