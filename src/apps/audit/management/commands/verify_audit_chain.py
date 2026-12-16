from django.core.management.base import BaseCommand

from apps.audit.models import Category, Result
from apps.audit.services import record_event, verify_with_checkpoints


class Command(BaseCommand):
    help = "Verify the audit log hash chain, HMACs and exported checkpoints (FR-07.09)."

    def handle(self, *args, **options):
        result = verify_with_checkpoints()
        record_event(
            category=Category.INTEGRITY,
            action="AUDIT_CHAIN_VERIFIED",
            result=Result.SUCCESS if result.ok else Result.FAILURE,
            changes={"checked": result.checked, "problems": len(result.problems)},
            failure_reason=None
            if result.ok
            else f"{result.first_problem.kind} at {result.first_problem.sequence}",
        )
        if result.ok:
            self.stdout.write(self.style.SUCCESS(f"OK: {result.checked} entries verified."))
            return
        for p in result.problems:
            self.stdout.write(self.style.ERROR(f"{p.kind} sequence={p.sequence}: {p.detail}"))
        raise SystemExit(2)
