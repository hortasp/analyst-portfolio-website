"""Request middleware for the public site."""

from django.conf import settings
from django.shortcuts import render


class SplashPageMiddleware:
    """When SiteSettings.splash_enabled is on, serve a minimal splash for public URLs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._bypass(request):
            return self.get_response(request)

        from .models import SiteSettings

        site = SiteSettings.load()
        if not site.splash_enabled:
            return self.get_response(request)

        message = site.t("splash_message") or ""
        return render(
            request,
            "core/splash.html",
            {
                "splash_message": message,
                "site": site,
            },
        )

    def _bypass(self, request) -> bool:
        path = request.path
        admin_prefix = "/" + settings.ADMIN_URL.lstrip("/")
        if path.startswith(admin_prefix):
            return True
        if path in {"/healthz", "/favicon.svg", "/robots.txt", "/sitemap.xml"}:
            return True
        if path.startswith("/i18n/"):
            return True
        static_url = getattr(settings, "STATIC_URL", "/static/") or "/static/"
        if path.startswith(static_url):
            return True
        media_url = getattr(settings, "MEDIA_URL", "") or ""
        if media_url and path.startswith(media_url):
            return True
        return False
