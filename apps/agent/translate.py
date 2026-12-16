"""Draft missing translations of any parler model with the configured LLM."""

import json

from django.conf import settings
from django.db import models

from .llm import get_client, record_usage
from .models import AgentConfig

SYSTEM = (
    "You translate website content for a professional portfolio. Translate every value of the "
    "JSON object you receive into the target language and return a JSON object with exactly the "
    "same keys. Preserve Markdown formatting, links, numbers, product and company names. Inside "
    "fenced ```chart, ```table and ```resources blocks keep the JSON valid and only translate "
    "human-readable strings (titles, labels, captions); never translate slugs, kinds or URLs."
)


def text_fields(obj) -> list[str]:
    translation_model = obj._parler_meta.root_model
    names = []
    for name in obj._parler_meta.get_translated_fields():
        field = translation_model._meta.get_field(name)
        if isinstance(field, models.CharField | models.TextField):
            names.append(name)
    return names


def source_values(obj, fields):
    languages = [settings.LANGUAGE_CODE] + [
        c for c in settings.SITE_LANGUAGES if c != settings.LANGUAGE_CODE
    ]
    best_lang, best = None, {}
    for lang in languages:
        if not obj.has_translation(lang):
            continue
        translation = obj.get_translation(lang)
        values = {f: getattr(translation, f) for f in fields if getattr(translation, f, "")}
        if len(values) > len(best):
            best_lang, best = lang, values
    return best_lang, best


def missing_fields(obj, lang, fields, source):
    if not obj.has_translation(lang):
        return list(source)
    translation = obj.get_translation(lang)
    return [f for f in source if not getattr(translation, f, "")]


def draft_translations(obj, client=None) -> list[str]:
    """Fill empty translated fields in every site language. Returns the languages updated."""
    config = AgentConfig.load()
    fields = text_fields(obj)
    source_lang, source = source_values(obj, fields)
    if not source:
        return []
    updated = []
    for lang in settings.SITE_LANGUAGES:
        if lang == source_lang:
            continue
        todo = missing_fields(obj, lang, fields, source)
        if not todo:
            continue
        client = client or get_client(config)
        payload = {f: source[f] for f in todo}
        response = client.chat.completions.create(
            model=config.model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM},
                {
                    "role": "user",
                    "content": f"Source language: {source_lang}. "
                    f"Target language: {lang}.\n" + json.dumps(payload, ensure_ascii=False),
                },
            ],
        )
        usage = getattr(response, "usage", None)
        record_usage(
            getattr(usage, "prompt_tokens", 0) or 0, getattr(usage, "completion_tokens", 0) or 0
        )
        try:
            translated = json.loads(response.choices[0].message.content or "{}")
        except json.JSONDecodeError:
            continue
        obj.set_current_language(lang)
        changed = False
        for field in todo:
            value = translated.get(field)
            if isinstance(value, str) and value.strip():
                max_length = getattr(
                    obj._parler_meta.root_model._meta.get_field(field), "max_length", None
                )
                setattr(obj, field, value[:max_length] if max_length else value)
                changed = True
        if changed:
            updated.append(lang)
    if updated:
        obj.save()
    return updated
