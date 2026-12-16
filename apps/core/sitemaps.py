from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.search.registry import KINDS, visible_kinds


class StaticSitemap(Sitemap):
    i18n = True

    def items(self):
        return ["home", "search"]

    def location(self, item):
        return reverse(item)


class ContentSitemap(Sitemap):
    i18n = True

    def items(self):
        objects = []
        for key in visible_kinds():
            if key == "certification":
                continue
            objects.extend(KINDS[key].model.objects.filter(published=True))
        return objects

    def location(self, obj):
        return obj.get_absolute_url()

    def lastmod(self, obj):
        return getattr(obj, "updated", None)


SITEMAPS = {"static": StaticSitemap, "content": ContentSitemap}
