import hashlib
import logging
import re
from collections import Counter

from django.conf import settings
from django.contrib import messages
from django.core.mail import EmailMessage
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET
from django_ratelimit.decorators import ratelimit

from .forms import ContactForm
from .models import ContactMessage, NavSection, Page, SiteSettings, Tag, ThemeSettings
from .sections import HOME_LIMITS, LOADERS, require_section

logger = logging.getLogger(__name__)


def client_ip_hash(request) -> str:
    key = getattr(settings, "RATELIMIT_IP_META_KEY", None) or "REMOTE_ADDR"
    ip = request.META.get(key, "") if isinstance(key, str) else ""
    ip = ip.split(",")[0].strip()
    return hashlib.sha256(f"{settings.SECRET_KEY}:{ip}".encode()).hexdigest() if ip else ""


def tag_cloud(language: str, limit: int = 40):
    from apps.search.models import SearchDocument
    from apps.search.registry import visible_kinds

    counts = Counter()
    for tag_slugs in SearchDocument.objects.filter(
        language=language, kind__in=visible_kinds()
    ).values_list("tag_slugs", flat=True):
        counts.update(tag_slugs.split())
    # Fetch one extra so callers can detect truncation.
    ranked = counts.most_common(limit + 1)
    has_more = len(ranked) > limit
    top = dict(ranked[:limit])
    tags = list(Tag.objects.filter(slug__in=top).prefetch_related("translations"))
    for tag in tags:
        tag.count = top[tag.slug]
    tags = sorted(tags, key=lambda t: (-t.count, t.display_name.lower()))
    return tags, has_more


def home(request):
    sections = []
    for section in NavSection.objects.filter(visible=True, show_on_home=True):
        if section.key == "agent":
            continue
        loader = LOADERS.get(section.key)
        if loader is None:
            continue
        data = loader(limit=HOME_LIMITS.get(section.key))
        if any(data.values()):
            sections.append(
                {"section": section, "template": f"sections/{section.key}.html", "data": data}
            )
    tags, tags_more = tag_cloud(translation.get_language(), limit=8)
    return render(
        request,
        "core/home.html",
        {
            "sections": sections,
            "tags": tags,
            "tags_more": tags_more,
            "on_home": True,
        },
    )


def tag_detail(request, slug):
    from apps.search.index import search

    tag = get_object_or_404(Tag, slug=slug)
    results = search(tags=[slug], limit=200)
    return render(request, "core/tag_detail.html", {"tag": tag, "results": results})


def page_detail(request, slug):
    page = get_object_or_404(Page.objects.published(), slug=slug)
    return render(request, "core/page.html", {"page": page})


def docs(request):
    require_section("docs")
    page = Page.objects.published().filter(slug="docs").first()
    return render(request, "core/page.html", {"page": page, "is_docs": True})


def _client_ip(request) -> str:
    key = getattr(settings, "RATELIMIT_IP_META_KEY", None) or "REMOTE_ADDR"
    ip = request.META.get(key, "") if isinstance(key, str) else ""
    return ip.split(",")[0].strip()


@ratelimit(key="ip", rate="3/h", method="POST", block=False)
def contact(request):
    section = require_section("contact")
    site = SiteSettings.load()
    data = request.POST.copy() if request.method == "POST" else None
    if (
        data is not None
        and "cf-turnstile-response" in data
        and not data.get("cf_turnstile_response")
    ):
        data["cf_turnstile_response"] = data.get("cf-turnstile-response", "")
    form = ContactForm(data, remote_ip=_client_ip(request))
    if request.method == "POST":
        if getattr(request, "limited", False):
            messages.error(request, _("Too many messages. Please try again later."))
        else:
            origin = request.headers.get("Origin") or ""
            referer = request.headers.get("Referer") or ""
            host = request.get_host()
            if origin and host not in origin:
                logger.warning("Contact form odd Origin=%s host=%s", origin, host)
            elif referer and host not in referer:
                logger.warning("Contact form odd Referer=%s host=%s", referer, host)
            if form.is_valid():
                if not form.is_spam():
                    _deliver(request, form, site)
                messages.success(request, _("Thanks! Your message has been sent."))
                return redirect(reverse("contact"))
    return render(request, "core/contact.html", {"form": form, "section": section})


def _deliver(request, form, site):
    data = form.cleaned_data
    record = ContactMessage.objects.create(
        name=data["name"],
        email=data["email"],
        subject=data.get("subject", ""),
        message=data["message"],
        language=translation.get_language() or "",
        ip_hash=client_ip_hash(request),
    )
    if not site.contact_email:
        return
    subject = f"[{site.owner_name}] {data.get('subject') or _('New contact message')}"
    body = f"{data['name']} <{data['email']}>\n\n{data['message']}"
    try:
        EmailMessage(subject, body, to=[site.contact_email], reply_to=[data["email"]]).send()
        record.emailed = True
        record.save(update_fields=["emailed"])
    except Exception:
        logger.exception("Contact email delivery failed")


@require_GET
def healthz(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@require_GET
def favicon(request):
    """SVG pawn painted with the current theme colour, unless a file was uploaded."""
    theme = ThemeSettings.load()
    if theme.favicon:
        return redirect(theme.favicon.url)
    primary = theme.primary_color if _HEX.match(theme.primary_color or "") else "#0f2744"
    body = render_to_string("brand/favicon.svg", {"primary": primary})
    response = HttpResponse(body, content_type="image/svg+xml")
    response["Cache-Control"] = "public, max-age=86400"
    return response


@require_GET
def robots(request):
    if settings.SITE_NOINDEX:
        body = "User-agent: *\nDisallow: /\n"
    else:
        body = f"User-agent: *\nSitemap: {request.build_absolute_uri(reverse('sitemap'))}\n"
    return HttpResponse(body, content_type="text/plain")


def ratelimited(request, exception=None):
    return render(request, "core/ratelimited.html", status=429)
