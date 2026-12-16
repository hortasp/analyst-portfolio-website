import tempfile
from pathlib import Path

from .dev import *  # noqa: F403

_TMP = Path(tempfile.mkdtemp(prefix="portfolio-tests-"))
DATA_DIR = _TMP
MEDIA_ROOT = _TMP / "media"
STATIC_ROOT = _TMP / "static"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": _TMP / "db.sqlite3",
    }
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
SILENCED_SYSTEM_CHECKS = ["django_ratelimit.E003", "django_ratelimit.W001"]
ADMIN_REQUIRE_OTP = False
TURNSTILE_SITE_KEY = ""
TURNSTILE_SECRET_KEY = ""

SITE_LANGUAGES = ["en", "es"]
LANGUAGES = [("en", "English"), ("es", "Español")]
LANGUAGE_CODE = "en"
PARLER_DEFAULT_LANGUAGE_CODE = "en"
PARLER_LANGUAGES = {
    None: ({"code": "en"}, {"code": "es"}),
    "default": {"fallbacks": ["en"], "hide_untranslated": False},
}
