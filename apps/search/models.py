from django.db import models


class SearchDocument(models.Model):
    """One row per (content item, language). Mirrored into the FTS5 table `search_fts`."""

    kind = models.CharField(max_length=30, db_index=True)
    object_id = models.PositiveBigIntegerField()
    slug = models.CharField(max_length=200)
    language = models.CharField(max_length=10, db_index=True)
    title = models.CharField(max_length=300)
    summary = models.TextField(blank=True)
    body = models.TextField(blank=True)
    tag_slugs = models.TextField(blank=True, help_text="Space-padded tag slugs for filtering.")
    tag_names = models.TextField(blank=True)
    url = models.CharField(max_length=300)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "object_id", "language"], name="unique_search_document"
            ),
        ]

    def __str__(self):
        return f"{self.kind}:{self.slug} ({self.language})"
