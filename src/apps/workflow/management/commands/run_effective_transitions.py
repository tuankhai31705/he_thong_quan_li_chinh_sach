from django.core.management.base import BaseCommand

from apps.workflow import engine


class Command(BaseCommand):
    help = "T12: make PUBLISHED versions EFFECTIVE once their effective date has come (idempotent)."

    def handle(self, *args, **options):
        activated = engine.run_effective_transitions()
        self.stdout.write(f"Activated versions: {len(activated)}")
