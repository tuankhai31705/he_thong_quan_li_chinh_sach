from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.integrity import services


class Command(BaseCommand):
    help = "Recompute content/file hashes and approval signatures for every version (scheduled)."

    def handle(self, *args, **options):
        system = get_user_model().objects.get(username="system")
        run = services.run_integrity_check(system, scheduled=True)
        self.stdout.write(f"Checked {run.versions_checked} versions, mismatches: {run.mismatch_count}")
