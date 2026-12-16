from django.conf import settings
from django.contrib import messages
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import path, reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from unfold.sites import UnfoldAdminSite


class PortfolioAdminSite(UnfoldAdminSite):
    """Unfold admin that requires a verified TOTP device when ADMIN_REQUIRE_OTP is on."""

    login_template = "admin/otp_login.html"

    def __init__(self, name="admin"):
        super().__init__(name)
        if settings.ADMIN_REQUIRE_OTP:
            from apps.core.forms import PortfolioOTPAuthenticationForm

            self.login_form = PortfolioOTPAuthenticationForm

    def has_permission(self, request):
        if not super().has_permission(request):
            return False
        if settings.ADMIN_REQUIRE_OTP:
            return request.user.is_verified()
        return True

    def each_context(self, request):
        context = super().each_context(request)
        context["require_otp"] = settings.ADMIN_REQUIRE_OTP
        return context

    def extra_urls(self):
        """Hook used by UnfoldAdminSite._get_extra_urls()."""
        return [
            path(
                "markdown-preview/",
                self.admin_view(self.markdown_preview),
                name="markdown_preview",
            ),
            path(
                "search/rebuild/",
                self.admin_view(self.rebuild_search),
                name="search_rebuild",
            ),
        ]

    @staticmethod
    @require_POST
    def markdown_preview(request):
        from apps.core.artifacts import render_markdown_with_artifacts

        html = render_markdown_with_artifacts(request.POST.get("text", ""), trusted=True)
        return JsonResponse({"html": html})

    @staticmethod
    def rebuild_search(request):
        from apps.search.index import rebuild_index

        count = rebuild_index()
        messages.success(
            request, _("Search index rebuilt: %(count)d documents.") % {"count": count}
        )
        return HttpResponseRedirect(request.META.get("HTTP_REFERER") or reverse("admin:index"))


def install_portfolio_admin_site():
    """Unfold's AppConfig.ready() replaces admin.site; put ours back with the same registry."""
    from django.contrib import admin
    from django.contrib.admin import sites

    if isinstance(admin.site, PortfolioAdminSite):
        return admin.site

    new_site = PortfolioAdminSite(name=admin.site.name)
    new_site._registry = admin.site._registry.copy()
    for model_admin in new_site._registry.values():
        model_admin.admin_site = new_site
    admin.site = new_site
    sites.site = new_site
    return new_site
