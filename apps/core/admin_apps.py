from django.contrib.admin.apps import AdminConfig


class PortfolioAdminConfig(AdminConfig):
    default_site = "apps.core.admin_site.PortfolioAdminSite"
