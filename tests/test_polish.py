import time

import pytest
from django.urls import reverse

from apps.agent.models import AgentConfig, Message, ToolCallLog
from apps.agent.templatetags.agent_tags import tool_label
from apps.agent.tools.project import read_project_file, search_project_docs
from apps.core.forms import ContactForm
from apps.core.models import NavSection, SiteSettings
from apps.importer.perfil_cv import parse_cv_markdown
from apps.stories.models import Story


@pytest.mark.django_db
def test_agent_bubble_when_enabled(client, demo):
    config = AgentConfig.load()
    config.enabled = True
    config.save()
    NavSection.objects.filter(key="agent").update(visible=True, show_on_home=False)
    response = client.get("/en/")
    assert response.status_code == 200
    assert b"agent-fab" in response.content
    assert b"data-agent-fab" in response.content
    # Agent section should not appear on the home stack
    assert b'id="section-agent"' not in response.content


@pytest.mark.django_db
def test_tool_chips_render(client, demo):
    config = AgentConfig.load()
    config.enabled = True
    config.save()
    from apps.agent.models import Conversation

    conversation = Conversation.objects.create(language="en")
    answer = Message.objects.create(
        conversation=conversation, role="assistant", text="Hi", blocks=[]
    )
    ToolCallLog.objects.create(message=answer, tool="search_content", duration_ms=12)
    session = client.session
    session["agent_conversation"] = str(conversation.pk)
    session.save()
    response = client.get(reverse("agent"))
    assert response.status_code == 200
    assert b"agent-tools" in response.content
    assert (
        b"Search portfolio" in response.content
        or tool_label("search_content").encode() in response.content
    )


def test_tool_label_mapping():
    assert "portfolio" in tool_label("search_content").lower() or "Search" in tool_label(
        "search_content"
    )
    assert tool_label("cis_search") == "CIS"


def test_project_file_allowlist():
    ok = read_project_file("README.md")
    assert "error" not in ok
    assert "analyst-portfolio" in ok["content"].lower() or "portfolio" in ok["content"].lower()
    denied = read_project_file(".env")
    assert denied["error"] == "not_allowlisted"
    denied2 = read_project_file("../README.md")
    assert denied2["error"] == "invalid_path"
    hits = search_project_docs("configuration", limit=5)
    assert hits["count"] >= 1


def test_contact_time_trap():
    form = ContactForm(
        data={
            "name": "Ada",
            "email": "ada@example.com",
            "message": "Hello there, interested in a chat.",
            "website": "",
            "form_started": str(int(time.time())),
        }
    )
    assert form.is_valid()
    assert form.is_spam()  # too fast
    form2 = ContactForm(
        data={
            "name": "Ada",
            "email": "ada@example.com",
            "message": "Hello there, interested in a chat.",
            "website": "",
            "form_started": str(int(time.time()) - 10),
        }
    )
    assert form2.is_valid()
    assert not form2.is_spam()


def test_contact_rejects_link_spam_name():
    form = ContactForm(
        data={
            "name": "Buy now https://spam.example",
            "email": "ada@example.com",
            "message": "Hi",
            "form_started": str(int(time.time()) - 10),
        }
    )
    assert not form.is_valid()


def test_contact_turnstile_required_when_enabled():
    form = ContactForm(
        data={
            "name": "Ada",
            "email": "ada@example.com",
            "message": "Hello there, interested in a chat.",
            "website": "",
            "form_started": str(int(time.time()) - 10),
            "cf_turnstile_response": "",
        },
        require_turnstile=True,
    )
    assert not form.is_valid()
    assert "captcha" in form.non_field_errors()[0].lower()


def test_turnstile_skipped_when_disabled():
    from apps.core.turnstile import verify_turnstile

    assert verify_turnstile("") is True


@pytest.mark.django_db
def test_provider_preset_applies():
    config = AgentConfig.load()
    config.provider = "openai"
    config.save()
    config.refresh_from_db()
    assert config.base_url == "https://api.openai.com/v1"
    assert config.api_key_env == "OPENAI_API_KEY"
    config.provider = "custom"
    config.base_url = "https://example.com/v1"
    config.model = "my-model"
    config.api_key_env = "CUSTOM_KEY"
    config.save()
    config.refresh_from_db()
    assert config.base_url == "https://example.com/v1"
    assert config.model == "my-model"


def test_parse_cv_markdown_sample():
    text = (
        "# Ada Analyst\n\n"
        "**Product Analytics**\n\n"
        "Vigo · Remote · open to work · +34 600 000 000 · ada@example.com\n\n"
        "## Profile\n\n"
        "I build warehouses.\n\n"
        "## Skills\n\n"
        "SQL · dbt · Python\n\n"
        "## Languages\n\n"
        "Spanish (native) · English (C2)\n\n"
        "## Experience\n\n"
        "### Acme · Analyst\n"
        "*Spain · 2020 – Present · Marketplace*\n\n"
        "- Built the warehouse.\n\n"
        "## Education\n\n"
        "**MSc Data** — Example University · 2020\n"
    )
    planned = parse_cv_markdown(text)
    assert planned.owner_name == "Ada Analyst"
    assert "warehouses" in planned.bio
    assert "SQL" in planned.skills
    assert planned.experiences[0]["organization"] == "Acme"
    assert planned.experiences[0]["achievements"]
    assert "@" not in planned.availability
    assert "600" not in planned.availability


@pytest.mark.django_db
def test_seed_persona_has_locked_stories(demo):
    assert SiteSettings.load().owner_name == "Pedro Carrera Hortas"
    story = Story.objects.get(slug="analytics-from-zero")
    body = story.safe_translation_getter("body", language_code="en") or ""
    assert body
    assert "Triggers" not in body
    assert "Live pitfalls" not in body
    assert Story.objects.published().filter(featured=True).exists()
