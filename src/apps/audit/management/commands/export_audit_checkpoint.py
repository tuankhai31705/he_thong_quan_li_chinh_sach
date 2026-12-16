from django.core.management.base import BaseCommand

from apps.audit.services import export_checkpoint


class Command(BaseCommand):
    help = "Export the current audit chain head to a signed file outside the database (BR-07.07)."

    def handle(self, *args, **options):
        checkpoint = export_checkpoint()
        if checkpoint is None:
            self.stdout.write("Audit log is empty; nothing exported.")
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Checkpoint #{checkpoint.sequence} -> {checkpoint.export_path}")
            )
