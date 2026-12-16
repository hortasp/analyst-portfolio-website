from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CoreConfig(AppConfig):
    default = True
    name = "apps.core"
    verbose_name = _("Site")

    def ready(self):
        from django.db.models.signals import post_migrate

        from . import signals
        from .admin_site import install_portfolio_admin_site

        # Unfold overwrites django.contrib.admin.site in its own ready(); restore ours
        # so custom admin URLs (markdown preview, search rebuild) and OTP stay wired.
        install_portfolio_admin_site()
        post_migrate.connect(signals.ensure_defaults, sender=self)
