from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AgentConfigApp(AppConfig):
    name = "apps.agent"
    label = "agent"
    verbose_name = _("Assistant")
