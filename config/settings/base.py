"""Settings shared by every environment. All deployment-specific values come from env vars."""

import os
from pathlib import Path

from django.conf.locale import LANG_INFO
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return int(value) if value else default


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

DATA_DIR = Path(env("DATA_DIR", str(BASE_DIR / "var"))).resolve()

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "apps.core.admin_apps.PortfolioAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    "parler",
    "apps.core",
    "apps.cv",
    "apps.stories",
    "apps.portfolio",
    "apps.search",
    "apps.agent",
    "apps.importer",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.SplashPageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "db.sqlite3",
        "OPTIONS": {
            "init_command": (
                "PRAGMA journal_mode=WAL;"
                "PRAGMA synchronous=NORMAL;"
                "PRAGMA foreign_keys=ON;"
                "PRAGMA busy_timeout=5000;"
            ),
            "transaction_mode": "IMMEDIATE",
            "timeout": 20,
        },
    }
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": str(DATA_DIR / "cache"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Languages: chosen per deployment, no schema migrations needed (django-parler).
SITE_LANGUAGES = env_list("SITE_LANGUAGES", "en,es")
# Prefer title-cased public names (LANG_INFO name_local is e.g. "español").
LANGUAGE_LABELS = {"en": "English", "es": "Español"}
LANGUAGES = [
    (code, LANGUAGE_LABELS.get(code) or LANG_INFO[code]["name_local"].title())
    for code in SITE_LANGUAGES
]
LANGUAGE_CODE = env("DEFAULT_LANGUAGE", SITE_LANGUAGES[0])
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
# First visit without a cookie follows Accept-Language via LocaleMiddleware.
# The language dropdown posts to set_language and sets this cookie afterward.
LANGUAGE_COOKIE_NAME = "django_language"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365  # 1 year
TIME_ZONE = env("TIME_ZONE", "UTC")
USE_TZ = True

PARLER_DEFAULT_LANGUAGE_CODE = LANGUAGE_CODE
PARLER_LANGUAGES = {
    None: tuple({"code": code} for code in SITE_LANGUAGES),
    "default": {"fallbacks": [LANGUAGE_CODE], "hide_untranslated": False},
}

STATIC_URL = "/static/"
STATIC_ROOT = Path(env("STATIC_ROOT", str(DATA_DIR / "static")))
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(DATA_DIR / "media")))
STUDY_MAX_UPLOAD_MB = env_int("STUDY_MAX_UPLOAD_MB", 25)
# World-readable so nginx (www-data) can serve /media/ from disk.
# 0o640 leaves uploads readable only by the app user/group → broken images in prod.
FILE_UPLOAD_PERMISSIONS = 0o644
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o755

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "webmaster@localhost")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# Cloudflare Turnstile (contact form). Both keys required to enable the widget.
TURNSTILE_SITE_KEY = env("TURNSTILE_SITE_KEY", "") or ""
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY", "") or ""

ADMIN_URL = (env("ADMIN_URL", "admin/") or "admin/").strip("/") + "/"
ADMIN_REQUIRE_OTP = env_bool("ADMIN_REQUIRE_OTP", True)
OTP_TOTP_ISSUER = env("OTP_TOTP_ISSUER", "Portfolio admin")

if env("RATELIMIT_IP_META_KEY"):
    RATELIMIT_IP_META_KEY = env("RATELIMIT_IP_META_KEY")
RATELIMIT_VIEW = "apps.core.views.ratelimited"

SITE_NOINDEX = env_bool("SITE_NOINDEX", False)
IS_STAGING = False

# Always-on attribution for the open-source shell (not admin- or env-configurable).
PROJECT_SOURCE_URL = "https://github.com/hortasp/analyst-portfolio-website"
PROJECT_SOURCE_AUTHOR = "Pedro Carrera Hortas"

X_FRAME_OPTIONS = "SAMEORIGIN"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

UNFOLD = {
    "SITE_TITLE": _("Portfolio admin"),
    "SITE_HEADER": _("Portfolio"),
    "SITE_URL": "/",
    "SHOW_LANGUAGES": False,
    # Blue primary (matches the public site default); Unfold's default primary is purple.
    "COLORS": {
        "primary": {
            "50": "oklch(97% 0.014 254.6)",
            "100": "oklch(93.2% 0.032 255.6)",
            "200": "oklch(88.2% 0.059 254.1)",
            "300": "oklch(80.9% 0.105 251.8)",
            "400": "oklch(70.7% 0.165 254.6)",
            "500": "oklch(62.3% 0.214 259.8)",
            "600": "oklch(54.6% 0.245 262.9)",
            "700": "oklch(48.8% 0.243 264.4)",
            "800": "oklch(42.4% 0.199 265.6)",
            "900": "oklch(37.9% 0.146 265.5)",
            "950": "oklch(28.2% 0.091 267.9)",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
    },
    "SITE_DROPDOWN": [
        {"icon": "public", "title": _("View site"), "link": "/"},
        {
            "icon": "search",
            "title": _("Rebuild search index"),
            "link": reverse_lazy("admin:search_rebuild"),
        },
    ],
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {"django": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}
