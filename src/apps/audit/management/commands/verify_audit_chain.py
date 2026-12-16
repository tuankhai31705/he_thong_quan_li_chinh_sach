from django.core.management.base import BaseCommand

from apps.audit.verification import run_verification


class Command(BaseCommand):
    help = "Verify the audit log hash chain, HMACs and exported checkpoints (FR-07.09)."

    def handle(self, *args, **options):
        result = run_verification()
        if result.ok:
            self.stdout.write(self.style.SUCCESS(f"OK: {result.checked} entries verified."))
            return
        for p in result.problems:
            self.stdout.write(self.style.ERROR(f"{p.kind} sequence={p.sequence}: {p.detail}"))
        raise SystemExit(2)
