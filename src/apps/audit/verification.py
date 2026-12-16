"""Chain verification used by the UI and the scheduled command (FR-07.09)."""

from .models import Category, Result
from .services import record_event, verify_with_checkpoints


def run_verification(actor=None, meta=None):
    result = verify_with_checkpoints()
    record_event(
        category=Category.INTEGRITY,
        action="AUDIT_CHAIN_VERIFIED",
        result=Result.SUCCESS if result.ok else Result.FAILURE,
        actor=actor,
        changes={"checked": result.checked, "problems": len(result.problems)},
        failure_reason=None
        if result.ok
        else f"{result.first_problem.kind} at {result.first_problem.sequence}",
        request_meta=meta,
    )
    return result
