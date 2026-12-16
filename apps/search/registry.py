"""The content kinds that are searchable, linkable as resources, and readable by the agent."""

from dataclasses import dataclass

from django.apps import apps
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Kind:
    key: str
    model_label: str
    label: str
    section: str  # NavSection key controlling visibility

    @property
    def model(self):
        return apps.get_model(self.model_label)


KINDS = {
    k.key: k
    for k in [
        Kind("experience", "cv.Experience", _("Experience"), "experience"),
        Kind("skill", "cv.Skill", _("Skill"), "skills"),
        Kind("tool", "cv.Tool", _("Tool"), "tools"),
        Kind("education", "cv.Education", _("Education"), "education"),
        Kind("certification", "cv.Certification", _("Certification"), "certifications"),
        Kind("story", "stories.Story", _("Story"), "stories"),
        Kind("study", "portfolio.Study", _("Study"), "portfolio"),
        Kind("page", "core.Page", _("Page"), ""),
    ]
}


def kind_for_model(model) -> Kind | None:
    label = model._meta.label
    for kind in KINDS.values():
        if kind.model_label == label:
            return kind
    return None


def hidden_sections() -> set[str]:
    from apps.core.models import NavSection

    return set(NavSection.objects.filter(visible=False).values_list("key", flat=True))


def visible_kinds() -> list[str]:
    hidden = hidden_sections()
    return [k.key for k in KINDS.values() if k.section not in hidden]


def get_public_object(kind_key: str, slug: str):
    kind = KINDS.get(kind_key)
    if not kind or kind_key not in visible_kinds():
        return None
    return kind.model.objects.filter(published=True, slug=slug).first()
