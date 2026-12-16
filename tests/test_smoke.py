import pytest
from django.urls import reverse

from apps.core.artifacts import blocks_from_markdown, validate_blocks
from apps.core.models import SiteSettings
from apps.cv.models import Experience
from apps.search.index import search
from apps.stories.models import Story


@pytest.mark.django_db
def test_home_loads_demo(client, demo):
    response = client.get("/")
    assert response.status_code == 302  # language redirect
    response = client.get("/en/")
    assert response.status_code == 200
    assert b"Pedro Carrera Hortas" in response.content
    assert b"brand__mark" in response.content
    assert b"hero__ornament" in response.content
    assert b"lang-select" in response.content
    assert b"language-select" in response.content
    assert b"English" in response.content
    assert b"Espa" in response.content  # Español (encoding-safe)
    assert b"home-section--compact" in response.content
    assert b"site-footer__credit" in response.content
    assert b"Open-source portfolio shell" in response.content
    assert b"Pedro Carrera Hortas" in response.content
    icon = client.get(reverse("favicon"))
    assert icon.status_code == 200
    assert icon["Content-Type"].startswith("image/svg+xml")
    assert b"#0f2744" in icon.content


@pytest.mark.django_db
def test_demo_content(demo):
    assert SiteSettings.load().owner_name == "Pedro Carrera Hortas"
    assert Experience.objects.published().count() >= 1
    assert Story.objects.published().filter(slug="analytics-from-zero").exists()
    results = search("dbt", language="en")
    assert len(results) >= 1


@pytest.mark.django_db
def test_story_and_search_pages(client, demo):
    assert (
        client.get(reverse("story_detail", kwargs={"slug": "analytics-from-zero"})).status_code
        == 200
    )
    assert client.get(reverse("search") + "?q=metrics").status_code == 200
    assert client.get(reverse("docs")).status_code == 200
    assert client.get(reverse("contact")).status_code == 200
    assert client.get(reverse("healthz")).status_code == 200


@pytest.mark.django_db
def test_accept_language_first_visit(client, demo):
    """Without a language cookie, `/` follows the browser Accept-Language header."""
    es = client.get("/", HTTP_ACCEPT_LANGUAGE="es", follow=False)
    assert es.status_code == 302
    assert es["Location"].startswith("/es/")

    en = client.get("/", HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9", follow=False)
    assert en.status_code == 302
    assert en["Location"].startswith("/en/")


@pytest.mark.django_db
def test_home_search_dock_and_spanish_chrome(client, demo):
    home = client.get("/en/")
    assert home.status_code == 200
    assert b"search-dock" in home.content
    assert b'id="search-dock-results"' in home.content
    assert home.content.count(b'id="search-results"') == 0

    search = client.get("/en/search/?q=dbt")
    assert search.status_code == 200
    assert search.content.count(b'id="search-results"') == 1

    es_home = client.get("/es/")
    assert es_home.status_code == 200
    assert b"Contactar" in es_home.content
    assert b"Buscar" in es_home.content


@pytest.mark.django_db
def test_splash_page_replaces_site(client, demo):
    site = SiteSettings.load()
    site.splash_enabled = True
    site.set_current_language("en")
    site.splash_message = "Down for a bit."
    site.set_current_language("es")
    site.splash_message = "Volvemos pronto."
    site.save()

    en = client.get("/en/")
    assert en.status_code == 200
    assert b"Down for a bit." in en.content
    assert b"splash-page" in en.content
    assert b"home-section" not in en.content

    es = client.get("/es/")
    assert es.status_code == 200
    assert b"Volvemos pronto." in es.content

    assert client.get(reverse("healthz")).status_code == 200


def test_artifact_chart_roundtrip():
    md = (
        "Intro\n\n```chart\n"
        '{"chart_type":"bar","title":"T","x":["a","b"],'
        '"series":[{"name":"n","data":[1,2]}],"source":"demo"}\n'
        "```\n"
    )
    blocks = blocks_from_markdown(md)
    assert blocks[0].type == "text"
    assert blocks[1].type == "chart"
    assert validate_blocks([{"type": "resources", "items": [{"kind": "story", "slug": "x"}]}])
