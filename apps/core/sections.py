"""Data loaders for each home/CV section, shared by the home page and section pages."""

from collections import OrderedDict

from django.http import Http404

from .models import NavSection


def require_section(key: str) -> NavSection:
    section = NavSection.objects.filter(key=key, visible=True).first()
    if section is None:
        raise Http404
    return section


def skills_data(limit=None):
    from apps.cv.models import Skill

    groups = OrderedDict()
    for skill in Skill.objects.published().prefetch_related("translations"):
        groups.setdefault(skill.t("category"), []).append(skill)
    return {"skill_groups": groups}


def tools_data(limit=None):
    from apps.cv.models import Tool

    groups = OrderedDict()
    for tool in Tool.objects.published().prefetch_related("translations"):
        groups.setdefault(tool.t("category"), []).append(tool)
    return {"tool_groups": groups}


def experience_data(limit=None):
    from apps.cv.models import Experience

    qs = Experience.objects.published().prefetch_related(
        "translations", "achievements__translations", "tags__translations"
    )
    return {"experiences": list(qs[:limit] if limit else qs)}


def education_data(limit=None):
    from apps.cv.models import Education

    return {"education": list(Education.objects.published().prefetch_related("translations"))}


def certifications_data(limit=None):
    from apps.cv.models import Certification

    return {
        "certifications": list(Certification.objects.published().prefetch_related("translations"))
    }


def languages_data(limit=None):
    from apps.cv.models import SpokenLanguage

    return {
        "spoken_languages": list(
            SpokenLanguage.objects.published().prefetch_related("translations")
        )
    }


def stories_data(limit=None):
    from apps.stories.models import Story

    qs = (
        Story.objects.published()
        .select_related("experience")
        .prefetch_related("translations", "tags__translations")
    )
    return {"stories": list(qs[:limit] if limit else qs)}


def portfolio_data(limit=None):
    from apps.portfolio.models import Study

    qs = Study.objects.published().prefetch_related("translations", "tags__translations")
    return {"studies": list(qs[:limit] if limit else qs)}


def agent_data(limit=None):
    from apps.agent.models import AgentConfig

    return {"agent_config": AgentConfig.load()}


LOADERS = {
    "skills": skills_data,
    "tools": tools_data,
    "experience": experience_data,
    "education": education_data,
    "certifications": certifications_data,
    "languages": languages_data,
    "stories": stories_data,
    "portfolio": portfolio_data,
    "agent": agent_data,
}

HOME_LIMITS = {"stories": 6, "portfolio": 4}
