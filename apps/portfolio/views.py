from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from apps.core.sections import require_section

from .models import Study

# Uploaded HTML runs with scripts but in an opaque origin: no cookies, no access to the site.
HTML_CSP = (
    "sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox; "
    "default-src 'none'; script-src 'unsafe-inline' https: data: blob:; "
    "style-src 'unsafe-inline' https: data:; img-src https: data: blob:; "
    "font-src https: data:; connect-src https:; frame-ancestors 'self'"
)


def study_list(request):
    section = require_section("portfolio")
    studies = Study.objects.published().prefetch_related("translations", "tags__translations")
    tag = request.GET.get("tag")
    if tag:
        studies = studies.filter(tags__slug=tag)
    return render(
        request,
        "core/section_page.html",
        {
            "section": section,
            "template": "sections/portfolio.html",
            "data": {"studies": studies},
            "full": True,
            "active_tag": tag,
        },
    )


def study_detail(request, slug):
    section = require_section("portfolio")
    study = get_object_or_404(Study.objects.published(), slug=slug)
    return render(request, "portfolio/study_detail.html", {"section": section, "obj": study})


@require_GET
def study_file(request, slug):
    require_section("portfolio")
    study = get_object_or_404(Study.objects.published(), slug=slug)
    if not study.file:
        raise Http404
    kind = study.file_kind
    response = FileResponse(
        study.file.open("rb"),
        content_type="application/pdf" if kind == "pdf" else "text/html; charset=utf-8",
    )
    response["Content-Disposition"] = "inline"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "public, max-age=3600"
    if kind == "html":
        response["Content-Security-Policy"] = HTML_CSP
    return response
