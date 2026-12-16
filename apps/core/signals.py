from django.conf import settings

DEFAULT_SECTIONS = [
    # key, show_on_home, show_in_nav, labels — stories/portfolio first on home
    ("stories", True, True, {"en": "Stories", "es": "Historias"}),
    ("portfolio", True, True, {"en": "Portfolio", "es": "Portfolio"}),
    ("experience", True, True, {"en": "Experience", "es": "Experiencia"}),
    ("skills", True, True, {"en": "Skills", "es": "Competencias"}),
    ("tools", True, True, {"en": "Tools", "es": "Herramientas"}),
    ("education", True, True, {"en": "Education", "es": "Formación"}),
    ("certifications", True, False, {"en": "Certifications", "es": "Certificaciones"}),
    ("languages", True, False, {"en": "Languages", "es": "Idiomas"}),
    ("agent", False, True, {"en": "Ask the assistant", "es": "Pregunta al asistente"}),
    ("contact", False, True, {"en": "Contact", "es": "Contacto"}),
    ("docs", False, True, {"en": "Docs", "es": "Documentación"}),
]


def ensure_defaults(**kwargs):
    """Create missing configuration rows so a fresh install renders immediately."""
    from .models import NavSection, SiteSettings, ThemeSettings

    SiteSettings.load()
    ThemeSettings.load()
    for order, (key, on_home, in_nav, labels) in enumerate(DEFAULT_SECTIONS):
        existing = NavSection.objects.filter(key=key).first()
        if existing:
            # Keep agent off the home splash even on older installs.
            if key == "agent" and existing.show_on_home:
                existing.show_on_home = False
                existing.save(update_fields=["show_on_home"])
            continue
        section = NavSection(key=key, show_on_home=on_home, show_in_nav=in_nav, order=order * 10)
        for code in settings.SITE_LANGUAGES:
            section.set_current_language(code)
            section.label = labels.get(code, labels["en"])
        section.save()
