from django.core.management.base import BaseCommand

from apps.search.index import rebuild_index


class Command(BaseCommand):
    help = "Rebuild the full-text search index from published content."

    def handle(self, **options):
        count = rebuild_index()
        self.stdout.write(self.style.SUCCESS(f"Indexed {count} documents."))
