from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.agent.models import AgentConfig, Conversation, ToolCache


class Command(BaseCommand):
    help = "Delete assistant conversations older than the configured retention and expired cache."

    def handle(self, **options):
        days = AgentConfig.load().retention_days
        cutoff = timezone.now() - timedelta(days=days)
        deleted, _ = Conversation.objects.filter(created__lt=cutoff).delete()
        cache, _ = ToolCache.objects.filter(expires_at__lt=timezone.now()).delete()
        self.stdout.write(f"Deleted {deleted} conversation rows and {cache} cache entries.")
