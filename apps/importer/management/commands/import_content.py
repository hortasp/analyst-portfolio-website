from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.importer.export import import_content


class Command(BaseCommand):
    help = "Import a content dump previously created by export_content."

    def add_arguments(self, parser):
        parser.add_argument("directory", type=str)
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Delete existing rows for each model before loading",
        )

    def handle(self, *args, **options):
        source = Path(options["directory"]).expanduser().resolve()
        if not (source / "manifest.json").is_file():
            raise CommandError(f"manifest.json not found in {source}")
        count = import_content(source, flush=options["flush"])
        from apps.search.index import rebuild_index

        docs = rebuild_index()
        self.stdout.write(
            self.style.SUCCESS(f"Loaded {count} fixtures. Search index rebuilt ({docs} documents).")
        )
