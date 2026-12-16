from pathlib import Path

from django.core.management.base import BaseCommand

from apps.importer.export import export_content


class Command(BaseCommand):
    help = "Export site content (settings, CV, stories, studies, agent config) to a directory."

    def add_arguments(self, parser):
        parser.add_argument("directory", type=str)

    def handle(self, *args, **options):
        dest = Path(options["directory"]).expanduser().resolve()
        manifest = export_content(dest)
        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {len(manifest['models'])} models "
                f"({len(manifest['media'])} media paths) to {dest}"
            )
        )
        if manifest["media"]:
            self.stdout.write("Copy MEDIA_ROOT files listed in manifest.json separately.")
