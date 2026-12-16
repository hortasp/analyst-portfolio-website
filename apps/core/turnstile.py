"""Cloudflare Turnstile verification for the contact form."""

from __future__ import annotations

import logging
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def turnstile_enabled() -> bool:
    return bool(getattr(settings, "TURNSTILE_SITE_KEY", "") and settings.TURNSTILE_SECRET_KEY)


def verify_turnstile(token: str, remote_ip: str = "") -> bool:
    """Return True if the token is valid (or Turnstile is not configured)."""
    if not turnstile_enabled():
        return True
    token = (token or "").strip()
    if not token:
        return False
    payload = {
        "secret": settings.TURNSTILE_SECRET_KEY,
        "response": token,
    }
    if remote_ip:
        payload["remoteip"] = remote_ip
    data = urllib.parse.urlencode(payload).encode()
    request = urllib.request.Request(VERIFY_URL, data=data, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=8) as response:  # noqa: S310
            import json

            body = json.loads(response.read().decode())
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        logger.warning("Turnstile verification failed: %s", exc)
        return False
    return bool(body.get("success"))
