from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.core import views as core_views
from apps.core.sitemaps import SITEMAPS
from apps.portfolio.views import study_file

urlpatterns = [
    path("healthz", core_views.healthz, name="healthz"),
    path("favicon.svg", core_views.favicon, name="favicon"),
    path("robots.txt", core_views.robots, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("files/studies/<slug:slug>/", study_file, name="study_file"),
    path(settings.ADMIN_URL, admin.site.urls),
]

urlpatterns += i18n_patterns(
    path("", core_views.home, name="home"),
    path("", include("apps.cv.urls")),
    path("stories/", include("apps.stories.urls")),
    path("portfolio/", include("apps.portfolio.urls")),
    path("search/", include("apps.search.urls")),
    path("assistant/", include("apps.agent.urls")),
    path("contact/", core_views.contact, name="contact"),
    path("docs/", core_views.docs, name="docs"),
    path("p/<slug:slug>/", core_views.page_detail, name="page"),
    path("tags/<slug:slug>/", core_views.tag_detail, name="tag"),
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
