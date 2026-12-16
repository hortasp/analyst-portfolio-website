import pytest
from django.core.cache import cache
from django.core.management import call_command


@pytest.fixture(autouse=True)
def _clear_caches():
    """Parler stores translations in Django's cache; clear between tests/DBs."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def demo(db):
    cache.clear()
    call_command("load_demo")
