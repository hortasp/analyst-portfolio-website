from django.shortcuts import get_object_or_404, render

from apps.core.sections import LOADERS, require_section

from .models import Education, Experience, Skill, Tool


def section_page(request, key):
    section = require_section(key)
    data = LOADERS[key]()
    if key == "education":
        data.update(LOADERS["certifications"]())
    return render(
        request,
        "core/section_page.html",
        {"section": section, "template": f"sections/{key}.html", "data": data, "full": True},
    )


def skills(request):
    return section_page(request, "skills")


def tools(request):
    return section_page(request, "tools")


def experience_list(request):
    return section_page(request, "experience")


def education(request):
    return section_page(request, "education")


def _term_detail(request, model, slug, section_key):
    section = require_section(section_key)
    obj = get_object_or_404(model.objects.published(), slug=slug)
    from apps.stories.models import Story

    relation = "skills" if model is Skill else "tools"
    experiences = obj.experiences.filter(published=True)
    stories = Story.objects.published().filter(**{relation: obj})
    tag_ids = list(obj.tags.values_list("id", flat=True))
    if tag_ids:
        stories = stories | Story.objects.published().filter(tags__in=tag_ids)
    return render(
        request,
        "cv/term_detail.html",
        {
            "section": section,
            "obj": obj,
            "experiences": experiences,
            "stories": stories.distinct(),
        },
    )


def skill_detail(request, slug):
    return _term_detail(request, Skill, slug, "skills")


def tool_detail(request, slug):
    return _term_detail(request, Tool, slug, "tools")


def experience_detail(request, slug):
    section = require_section("experience")
    obj = get_object_or_404(Experience.objects.published(), slug=slug)
    return render(
        request,
        "cv/experience_detail.html",
        {
            "section": section,
            "obj": obj,
            "achievements": obj.achievements.all(),
            "stories": obj.stories.filter(published=True),
            "studies": obj.studies.filter(published=True),
            "skills": obj.skills.filter(published=True),
            "tools": obj.tools.filter(published=True),
        },
    )


def education_detail(request, slug):
    section = require_section("education")
    obj = get_object_or_404(Education.objects.published(), slug=slug)
    return render(request, "cv/education_detail.html", {"section": section, "obj": obj})
