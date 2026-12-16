from django.shortcuts import get_object_or_404, render

from apps.core.sections import require_section

from .models import Story


def story_list(request):
    section = require_section("stories")
    stories = (
        Story.objects.published()
        .select_related("experience")
        .prefetch_related("translations", "tags__translations")
    )
    tag = request.GET.get("tag")
    if tag:
        stories = stories.filter(tags__slug=tag)
    return render(
        request,
        "core/section_page.html",
        {
            "section": section,
            "template": "sections/stories.html",
            "data": {"stories": stories},
            "full": True,
            "active_tag": tag,
        },
    )


def story_detail(request, slug):
    section = require_section("stories")
    story = get_object_or_404(Story.objects.published(), slug=slug)
    related = (
        Story.objects.published()
        .filter(tags__in=story.tags.all())
        .exclude(pk=story.pk)
        .distinct()[:4]
    )
    return render(
        request, "stories/story_detail.html", {"section": section, "obj": story, "related": related}
    )
