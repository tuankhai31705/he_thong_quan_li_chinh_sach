from django.core.management.base import BaseCommand

from apps.distribution import services


class Command(BaseCommand):
    help = "Remind recipients who have not acknowledged an EFFECTIVE policy near/after its deadline."

    def handle(self, *args, **options):
        count = services.run_automatic_reminders()
        self.stdout.write(f"Reminders sent: {count}")
