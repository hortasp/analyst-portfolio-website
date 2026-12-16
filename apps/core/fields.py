from django.db import models


class MarkdownField(models.TextField):
    """A TextField edited with the Markdown widget (live preview, artifact blocks)."""

    def formfield(self, **kwargs):
        from .widgets import MarkdownWidget

        kwargs.setdefault("widget", MarkdownWidget)
        return super().formfield(**kwargs)
