from django.core.management.base import BaseCommand

from apps.reviews import services


class Command(BaseCommand):
    help = "Notify owners/assignees of policies whose periodic review is near or overdue."

    def handle(self, *args, **options):
        self.stdout.write(f"Review reminders sent: {services.run_review_reminders()}")
