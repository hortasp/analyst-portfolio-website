from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.importer.jsonresume import import_jsonresume


class Command(BaseCommand):
    help = "Import a JSON Resume file into the CV models (one language per file)."

    def add_arguments(self, parser):
        parser.add_argument("file", type=str, help="Path to resume.json")
        parser.add_argument("--language", default="en", help="Language code for translated fields")
        parser.add_argument(
            "--as-tools", action="store_true", help="Also create Tool rows from skill keywords"
        )
        parser.add_argument(
            "--no-site",
            action="store_true",
            help="Do not update SiteSettings / SocialLink from basics",
        )

    def handle(self, *args, **options):
        path = Path(options["file"]).expanduser().resolve()
        if not path.is_file():
            raise CommandError(f"File not found: {path}")
        counts = import_jsonresume(
            path,
            options["language"],
            as_tools=options["as_tools"],
            update_site=not options["no_site"],
        )
        self.stdout.write(
            self.style.SUCCESS(f"Imported {path.name} ({options['language']}): {counts}")
        )
