"""Test helpers that simulate Workflow Engine transitions (Phase 5) with legal DB updates."""

from django.utils import timezone

from apps.policies.models import Policy, PolicyVersion


def force_status(version, status):
    """Plain status change (the status column is not guarded by triggers)."""
    PolicyVersion.objects.filter(pk=version.pk).update(status=status)
    version.refresh_from_db()


def force_effective(version, approver):
    """DRAFT -> PENDING_APPROVAL -> APPROVED (sets approval columns, the only legal moment) -> EFFECTIVE."""
    force_status(version, "PENDING_APPROVAL")
    now = timezone.now()
    PolicyVersion.objects.filter(pk=version.pk).update(
        status="APPROVED", approved_hash=version.content_hash, approved_by=approver, approved_at=now
    )
    PolicyVersion.objects.filter(pk=version.pk).update(
        status="EFFECTIVE", effective_date=now.date(), effective_at=now, published_at=now
    )
    Policy.objects.filter(pk=version.policy_id).update(status="ACTIVE", current_version=version)
    version.refresh_from_db()
    return version
