from django.conf import settings

from .models import NavSection, Page, SiteSettings, SocialLink, ThemeSettings


def site(request):
    if request.path.startswith("/" + settings.ADMIN_URL):
        return {}
    from apps.agent.models import AgentConfig

    sections = list(NavSection.objects.filter(visible=True).prefetch_related("translations"))
    visible_keys = {s.key for s in sections}
    agent = AgentConfig.load()
    agent_enabled = agent.enabled and "agent" in visible_keys
    fab_messages = []
    if agent_enabled:
        from apps.agent.views import session_messages

        fab_messages = session_messages(request)
    return {
        "site": SiteSettings.load(),
        "theme": ThemeSettings.load(),
        "nav_sections": [
            s for s in sections if s.show_in_nav and (s.key != "agent" or agent.enabled)
        ],
        "visible_sections": visible_keys,
        "social_links": SocialLink.objects.all(),
        "nav_pages": Page.objects.published().filter(show_in_nav=True).exclude(slug="docs"),
        "agent_config": agent,
        "agent_enabled": agent_enabled,
        "agent_fab_messages": fab_messages,
        "site_noindex": settings.SITE_NOINDEX,
        "turnstile_site_key": getattr(settings, "TURNSTILE_SITE_KEY", "") or "",
        "project_source_url": settings.PROJECT_SOURCE_URL,
        "project_source_author": settings.PROJECT_SOURCE_AUTHOR,
    }
