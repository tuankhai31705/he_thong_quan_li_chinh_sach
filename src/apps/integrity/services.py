"""Integrity checks (FR-05.07/08): recompute content hashes, stored-file hashes and approval
signatures and compare them with what was recorded. Results are append-only; the banner on a
version shows the findings of the latest run that covered it."""

from __future__ import annotations

import hashlib
import logging
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.accounts.roles import ADMINISTRATOR
from apps.audit.models import Category, Result
from apps.audit.services import record_event
from apps.core.permissions import require_perm
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.policies.integrity import compute_content_hash
from apps.policies.models import PolicyVersion
from apps.workflow import engine
from apps.workflow.models import ApprovalDecision

from .models import FindingKind, IntegrityFinding, IntegrityRun

logger = logging.getLogger(__name__)
NOTIFY_KIND = "integrity_mismatch"
NOTIFY_DEDUP_HOURS = 24


def _file_ok(stored) -> bool:
    try:
        handle = default_storage.open(stored.storage_path, "rb")
    except (FileNotFoundError, OSError):
        return False
    digest = hashlib.sha256()
    with handle:
        for chunk in iter(lambda: handle.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == stored.sha256


def check_version(version: PolicyVersion, file_cache: dict | None = None) -> list[tuple[str, str]]:
    """Return [(kind, detail)] for every mismatch found on one version (empty = intact)."""
    cache = file_cache if file_cache is not None else {}
    problems: list[tuple[str, str]] = []
    if compute_content_hash(version) != version.content_hash:
        problems.append((FindingKind.CONTENT_HASH, "Mã băm tính lại khác mã băm đã lưu."))
    for attachment in version.attachments.select_related("file"):
        stored = attachment.file
        if stored.pk not in cache:
            cache[stored.pk] = _file_ok(stored)
        if not cache[stored.pk]:
            problems.append(
                (FindingKind.FILE_HASH, f"Tệp '{attachment.original_name}' thiếu hoặc sai mã băm."[:300])
            )
    decisions = ApprovalDecision.objects.filter(approval_request__version=version).select_related(
        "approval_request"
    )
    for decision in decisions:
        if not engine.verify_decision_signature(decision):
            problems.append((FindingKind.APPROVAL_SIGNATURE, "Chữ ký của bản ghi phê duyệt không hợp lệ."))
        elif (
            decision.decision == ApprovalDecision.Decision.APPROVED
            and version.approved_hash
            and decision.content_hash != version.approved_hash
        ):
            problems.append(
                (FindingKind.APPROVAL_SIGNATURE, "Mã băm đã phê duyệt không khớp bản ghi phê duyệt.")
            )
    return problems


def _recipients(exclude=None):
    User = get_user_model()
    from django.db.models import Q

    users = User.objects.filter(is_active=True).filter(
        Q(groups__name=ADMINISTRATOR)
        | Q(
            groups__permissions__codename="verify_integrity",
            groups__permissions__content_type__app_label="policies",
        )
        | Q(user_permissions__codename="verify_integrity")
    )
    return list(users.distinct())


def run_integrity_check(
    actor, version: PolicyVersion | None = None, *, scheduled: bool = False, meta=None
) -> IntegrityRun:
    """Check one version or all of them. Needs `policies.verify_integrity` (the scheduler runs as
    the `system` user, which is allowed)."""
    if not (scheduled and getattr(actor, "is_system", False)):
        require_perm(actor, "policies.verify_integrity")
    versions = list(PolicyVersion.objects.select_related("policy").order_by("id"))
    if version is not None:  # always check what is stored now, never a possibly stale instance
        versions = [v for v in versions if v.pk == version.pk]
    cache: dict = {}
    results = [(v, check_version(v, cache)) for v in versions]
    mismatches = sum(len(p) for _, p in results)
    with transaction.atomic():
        run = IntegrityRun.objects.create(
            version=version,
            run_by=actor,
            scheduled=scheduled,
            versions_checked=len(versions),
            mismatch_count=mismatches,
        )
        record_event(
            category=Category.INTEGRITY,
            action="INTEGRITY_CHECK_RUN",
            actor=actor,
            resource_type="integrity_run",
            resource_id=run.pk,
            policy_version_id=version.pk if version else None,
            changes={"versions_checked": len(versions), "mismatches": mismatches, "scheduled": scheduled},
            request_meta=meta,
        )
        for v, problems in results:
            if not problems:
                continue
            IntegrityFinding.objects.bulk_create(
                [IntegrityFinding(run=run, version=v, kind=k, detail=d) for k, d in problems]
            )
            record_event(
                category=Category.INTEGRITY,
                action="INTEGRITY_MISMATCH",
                result=Result.FAILURE,
                actor=actor,
                resource_type="policy_version",
                resource_id=v.pk,
                policy_version_id=v.pk,
                changes={"kinds": sorted({k for k, _ in problems})},
                failure_reason="INTEGRITY_CHECK_FAILED",
                request_meta=meta,
            )
            _notify_mismatch(v)
    return run


def _notify_mismatch(version: PolicyVersion) -> None:
    link = f"/versions/{version.pk}/"
    since = timezone.now() - timedelta(hours=NOTIFY_DEDUP_HOURS)
    already = set(
        Notification.objects.filter(kind=NOTIFY_KIND, link_path=link, created_at__gte=since).values_list(
            "recipient_id", flat=True
        )
    )
    recipients = [u for u in _recipients() if u.pk not in already]
    notify(
        recipients,
        kind=NOTIFY_KIND,
        title=f"Phát hiện sai lệch toàn vẹn: {version.policy.code} v{version.major}.{version.minor}",
        body="Kiểm tra toàn vẹn phát hiện dữ liệu không khớp mã băm đã lưu. Cần điều tra.",
        link_path=link,
    )


def open_findings(version: PolicyVersion) -> list[IntegrityFinding]:
    """Findings of the latest run that covered this version (a clean later run clears the banner)."""
    runs = IntegrityRun.objects.filter(versions_checked__gt=0).filter(pk__in=_covering_run_ids(version))
    latest = runs.aggregate(m=Max("pk"))["m"]
    if latest is None:
        return []
    return list(IntegrityFinding.objects.filter(run_id=latest, version=version))


def _covering_run_ids(version: PolicyVersion):
    from django.db.models import Q

    return IntegrityRun.objects.filter(Q(version__isnull=True) | Q(version=version)).values("pk")


def recent_runs(limit: int = 20):
    return IntegrityRun.objects.select_related("run_by", "version", "version__policy")[:limit]
