import os

from django.db.models import F
from django.utils import timezone

from .models import AgentConfig, DailyUsage


class AgentUnavailable(Exception):
    pass


def get_client(config: AgentConfig | None = None):
    from openai import OpenAI

    config = config or AgentConfig.load()
    api_key = os.environ.get(config.api_key_env or "", "")
    if not api_key:
        raise AgentUnavailable(f"Environment variable {config.api_key_env} is not set.")
    return OpenAI(
        base_url=config.base_url, api_key=api_key, timeout=config.request_timeout, max_retries=1
    )


def budget_exhausted(config: AgentConfig) -> bool:
    if not config.daily_token_budget:
        return False
    usage = DailyUsage.objects.filter(date=timezone.localdate()).first()
    return bool(usage and usage.total_tokens >= config.daily_token_budget)


def record_usage(prompt_tokens: int, completion_tokens: int, requests: int = 0):
    usage, _ = DailyUsage.objects.get_or_create(date=timezone.localdate())
    DailyUsage.objects.filter(pk=usage.pk).update(
        prompt_tokens=F("prompt_tokens") + prompt_tokens,
        completion_tokens=F("completion_tokens") + completion_tokens,
        requests=F("requests") + requests,
    )
