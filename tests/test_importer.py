import pytest
from django.core.management import call_command

from apps.importer.models import ImportProfile, SectionRule
from apps.stories.models import Story


@pytest.mark.django_db
def test_import_markdown(tmp_path, demo):
    content = tmp_path / "stories"
    content.mkdir()
    (content / "demo-story.md").write_text(
        "---\n"
        "title: Imported story\n"
        "description: A short summary\n"
        "status: locked\n"
        "tags: [dbt, metrics]\n"
        "company: DocPlanner\n"
        "---\n\n"
        "Preamble kept.\n\n"
        "## 60–90s version (memorize)\n\n"
        "This is the public body.\n\n"
        "## Live pitfalls\n\n"
        "Secret coaching — strip me.\n",
        encoding="utf-8",
    )
    profile = ImportProfile.objects.create(
        name="Locked stories",
        slug="locked-stories",
        target="story",
        language="en",
        filters={"status": "locked"},
        publish=True,
        field_mapping={
            "title": "title",
            "description": "summary",
            "tags": "tags",
            "company": "experience",
        },
        preamble_action="keep_as_body",
        default_action="strip",
    )
    SectionRule.objects.create(
        profile=profile, heading_pattern=r"60.?90", action="keep_as_body", order=1
    )
    SectionRule.objects.create(profile=profile, heading_pattern=r"pitfall", action="strip", order=2)

    call_command("import_markdown", str(content), profile="locked-stories")
    story = Story.objects.get(slug="imported-story")
    assert "public body" in story.safe_translation_getter("body", language_code="en")
    assert "Secret coaching" not in (
        story.safe_translation_getter("body", language_code="en") or ""
    )
    assert story.experience is not None
