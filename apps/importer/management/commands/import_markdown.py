from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.importer.markdown_import import apply_item, iter_files, plan_file
from apps.importer.models import ImportProfile


class Command(BaseCommand):
    help = "Import Markdown files using an ImportProfile stored in the database."

    def add_arguments(self, parser):
        parser.add_argument("directory", type=str, help="Root directory of Markdown files")
        parser.add_argument("--profile", required=True, help="ImportProfile slug")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        root = Path(options["directory"]).expanduser().resolve()
        if not root.is_dir():
            raise CommandError(f"Not a directory: {root}")
        profile = (
            ImportProfile.objects.filter(slug=options["profile"]).prefetch_related("rules").first()
        )
        if profile is None:
            raise CommandError(f"Unknown import profile: {options['profile']}")

        files = iter_files(root, profile)
        if not files:
            self.stdout.write(self.style.WARNING("No matching files."))
            return
        for path in files:
            item = plan_file(profile, path, root)
            result = apply_item(profile, item, dry_run=options["dry_run"])
            self.stdout.write(result)
        self.stdout.write(
            self.style.SUCCESS(
                f"{'Dry-run' if options['dry_run'] else 'Import'} finished ({len(files)} files)."
            )
        )
