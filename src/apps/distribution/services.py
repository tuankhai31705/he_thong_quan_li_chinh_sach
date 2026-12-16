"""Distribution, acknowledgement and reminders (FR-04.03–04.12).

State transitions of the version itself (publish/activate/supersede) live in the Workflow
Engine; this module holds the pure building blocks they call and the non-transition actions."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone

from apps.audit.models import Category
from apps.audit.services import record_event
from apps.core.audit_helpers import record_denied
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import require_perm
from apps.notifications.services import notify
from apps.policies.integrity import compute_content_hash
from apps.policies.models import VersionStatus

from .models import (
    Acknowledgement,
    DistributionTarget,
    PolicyPublication,
    PolicyRecipient,
    RecipientStatus,
    TargetType,
)

User = get_user_model()
MAX_NOTE = 2000


def _deny(code, message):
    raise BusinessRuleViolation(code, message)


# ------------------------------------------------------------------ targets and recipients


def default_target_specs(policy) -> list[dict]:
    """Audience implied by the policy scope (FR-02.04): everyone, or the scope departments."""
    if policy.applies_to_all:
        return [{"type": TargetType.ALL}]
    return [{"type": TargetType.DEPARTMENT, "department": d} for d in policy.scope_departments.all()]


def _validate_spec(spec: dict) -> dict:
    kind = spec.get("type")
    if kind == TargetType.ALL:
        return {"type": kind}
    key = {TargetType.DEPARTMENT: "department", TargetType.ROLE: "group", TargetType.USER: "user"}.get(kind)
    if key is None or spec.get(key) is None:
        _deny(ErrorCode.VALIDATION_ERROR, "Đối tượng phân phối không hợp lệ.")
    return {"type": kind, key: spec[key]}


def audience(spec: dict):
    """Active, non-system users selected by one target spec."""
    users = User.objects.filter(is_active=True, is_system=False)
    kind = spec["type"]
    if kind == TargetType.DEPARTMENT:
        return users.filter(department=spec["department"])
    if kind == TargetType.ROLE:
        return users.filter(groups=spec["group"])
    if kind == TargetType.USER:
        return users.filter(pk=spec["user"].pk)
    return users


def add_targets(publication, specs, actor, *, now=None) -> list[PolicyRecipient]:
    """Create targets and recipients (deduplicated by user). Returns the NEW recipients only."""
    now = now or timezone.now()
    known = set(
        PolicyRecipient.objects.filter(version_id=publication.version_id).values_list("user_id", flat=True)
    )
    created = []
    for raw in specs:
        spec = _validate_spec(raw)
        target = DistributionTarget.objects.create(
            publication=publication,
            target_type=spec["type"],
            department=spec.get("department"),
            group=spec.get("group"),
            user=spec.get("user"),
            added_by=actor,
            added_at=now,
        )
        fresh = [u for u in audience(spec).order_by("pk") if u.pk not in known]
        known.update(u.pk for u in fresh)
        created.extend(
            PolicyRecipient.objects.create(
                version_id=publication.version_id, user=u, first_target=target, assigned_at=now
            )
            for u in fresh
        )
    return created


def create_publication(version, actor, *, effective_date, ack_due_date, note, specs, now=None):
    """Called by the engine (T11) inside its transaction."""
    now = now or timezone.now()
    publication = PolicyPublication.objects.create(
        version=version,
        published_by=actor,
        published_at=now,
        effective_date=effective_date,
        ack_due_date=ack_due_date,
        note=note,
    )
    recipients = add_targets(publication, specs, actor, now=now)
    if not recipients:
        _deny(ErrorCode.VALIDATION_ERROR, "Đối tượng phân phối không có người dùng hợp lệ nào.")
    return publication, recipients


def cancel_pending_recipients(version) -> int:
    return PolicyRecipient.objects.filter(version=version, status=RecipientStatus.PENDING).update(
        status=RecipientStatus.CANCELLED
    )


def _safe_body(version) -> str:
    """Titles of CONFIDENTIAL policies must not travel by email (SECURITY_DESIGN: least disclosure)."""
    if version.classification == "CONFIDENTIAL":
        return "Chính sách mật. Đăng nhập hệ thống để xem nội dung."
    return version.title


def notify_new_effective(version, recipients) -> None:
    notify(
        [r.user for r in recipients],
        kind="POLICY_EFFECTIVE",
        title=f"Chính sách mới cần xác nhận: {version.policy.code} v{version.label}",
        body=_safe_body(version),
        link_path="/me/policies/",
        email=True,
    )


def pending_recipients(version):
    return PolicyRecipient.objects.filter(version=version, status=RecipientStatus.PENDING).select_related(
        "user"
    )


# ------------------------------------------------------------------ management actions


def _check_manage(actor, publication) -> None:
    require_perm(actor, "distribution.manage_distribution")
    policy = publication.version.policy
    if actor.pk != policy.owner_id and not actor.has_perm("policies.manage_any_policy"):
        _deny(ErrorCode.PERMISSION_DENIED, "Chỉ người phụ trách chính sách mới quản lý phân phối.")


def manage_add_targets(actor, publication, specs, *, meta=None) -> int:
    """FR-04.03/04: extend the audience after publication."""
    try:
        with transaction.atomic():
            publication = (
                PolicyPublication.objects.select_for_update()
                .select_related("version__policy")
                .get(pk=publication.pk)
            )
            _check_manage(actor, publication)
            version = publication.version
            if version.status not in (VersionStatus.PUBLISHED, VersionStatus.EFFECTIVE):
                _deny(
                    ErrorCode.INVALID_TRANSITION,
                    "Chỉ thêm người nhận cho phiên bản đã ban hành và còn hiệu lực.",
                )
            if not specs:
                _deny(ErrorCode.VALIDATION_ERROR, "Chọn ít nhất một đối tượng.")
            new = add_targets(publication, specs, actor)
            if version.status == VersionStatus.EFFECTIVE:
                notify_new_effective(version, new)
            record_event(
                category=Category.DISTRIBUTION,
                action="DISTRIBUTION_TARGETS_ADDED",
                actor=actor,
                resource_type="publication",
                resource_id=publication.pk,
                policy_version_id=version.pk,
                changes={"targets": [s["type"] for s in specs], "new_recipients": len(new)},
                request_meta=meta,
            )
            return len(new)
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.DISTRIBUTION,
            action="DISTRIBUTION_TARGETS_ADDED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="publication",
            resource_id=publication.pk,
            policy_version_id=publication.version_id,
        )
        raise


def send_reminders(actor, publication, *, user_ids=None, meta=None, automatic=False) -> int:
    """FR-04.10: remind PENDING recipients of an EFFECTIVE version (never those who acknowledged)."""
    try:
        with transaction.atomic():
            publication = PolicyPublication.objects.select_related("version__policy").get(pk=publication.pk)
            if not automatic:
                _check_manage(actor, publication)
            version = publication.version
            if version.status != VersionStatus.EFFECTIVE:
                _deny(ErrorCode.INVALID_TRANSITION, "Chỉ nhắc nhở với phiên bản đang có hiệu lực.")
            qs = (
                PolicyRecipient.objects.select_for_update()
                .filter(version=version, status=RecipientStatus.PENDING)
                .select_related("user")
            )
            if user_ids is not None:
                qs = qs.filter(user_id__in=list(user_ids))
            if not automatic:  # FR-04.10: manual reminders cannot be used to spam recipients
                cooldown = timedelta(minutes=settings.ACK_MANUAL_REMINDER_COOLDOWN_MINUTES)
                qs = qs.filter(
                    Q(last_reminded_at__isnull=True) | Q(last_reminded_at__lte=timezone.now() - cooldown)
                )
            recipients = list(qs)
            now = timezone.now()
            if recipients:
                notify(
                    [r.user for r in recipients],
                    kind="ACK_REMINDER",
                    title=f"Nhắc xác nhận chính sách {version.policy.code} v{version.label}",
                    body=_safe_body(version)
                    + (
                        f" – hạn xác nhận {publication.ack_due_date:%d/%m/%Y}"
                        if publication.ack_due_date
                        else ""
                    ),
                    link_path="/me/policies/",
                    email=True,
                )
                PolicyRecipient.objects.filter(pk__in=[r.pk for r in recipients]).update(
                    last_reminded_at=now, reminder_count=F("reminder_count") + 1
                )
            record_event(
                category=Category.DISTRIBUTION,
                action="ACK_REMINDER_SENT",
                actor=actor,
                resource_type="publication",
                resource_id=publication.pk,
                policy_version_id=version.pk,
                changes={"count": len(recipients), "automatic": automatic},
                request_meta=meta,
            )
            return len(recipients)
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.DISTRIBUTION,
            action="ACK_REMINDER_SENT",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="publication",
            resource_id=publication.pk,
            policy_version_id=publication.version_id,
        )
        raise


def due_for_automatic_reminder(today=None, now=None):
    """Publications whose version is EFFECTIVE, with an acknowledgement deadline that is near or
    past, and recipients not reminded within the configured interval."""
    today = today or timezone.localdate()
    now = now or timezone.now()
    horizon = today + timedelta(days=settings.ACK_REMINDER_DAYS_BEFORE)
    return (
        PolicyPublication.objects.filter(
            version__status=VersionStatus.EFFECTIVE, ack_due_date__isnull=False, ack_due_date__lte=horizon
        )
        .filter(Q(version__recipients__status=RecipientStatus.PENDING))
        .distinct()
    )


def run_automatic_reminders(today=None, now=None) -> int:
    now = now or timezone.now()
    system = User.objects.get(username="system")
    cutoff = now - timedelta(hours=settings.ACK_REMINDER_INTERVAL_HOURS)
    total = 0
    for publication in due_for_automatic_reminder(today, now):
        ids = list(
            PolicyRecipient.objects.filter(version=publication.version, status=RecipientStatus.PENDING)
            .filter(Q(last_reminded_at__isnull=True) | Q(last_reminded_at__lte=cutoff))
            .values_list("user_id", flat=True)
        )
        if ids:
            total += send_reminders(system, publication, user_ids=ids, automatic=True)
    return total


# ------------------------------------------------------------------ acknowledgement


def acknowledge(actor, recipient_id: int, *, confirmed: bool, meta=None) -> Acknowledgement:
    """FR-04.08. `actor` is the session user; the recipient row must belong to them (BR-04.03/04)."""
    try:
        require_perm(actor, "distribution.acknowledge_policy")
        with transaction.atomic():
            recipient = (
                PolicyRecipient.objects.select_for_update()
                .select_related("version__policy")
                .filter(pk=recipient_id, user=actor)
                .first()
            )
            if recipient is None:
                _deny(ErrorCode.PERMISSION_DENIED, "Bạn không phải người nhận của phiên bản này.")
            version = recipient.version
            if recipient.status == RecipientStatus.ACKNOWLEDGED:
                _deny(ErrorCode.ALREADY_PROCESSED, "Bạn đã xác nhận phiên bản này.")
            if recipient.status == RecipientStatus.CANCELLED or version.status != VersionStatus.EFFECTIVE:
                _deny(ErrorCode.INVALID_TRANSITION, "Phiên bản này hiện không cần xác nhận.")
            if not confirmed:
                _deny(ErrorCode.VALIDATION_ERROR, "Cần tích chọn cam kết đã đọc trước khi xác nhận.")
            if compute_content_hash(version) != version.content_hash:
                _deny(ErrorCode.INTEGRITY_MISMATCH, "Nội dung chính sách không khớp mã băm đã lưu.")
            ack = Acknowledgement.objects.create(
                recipient=recipient,
                version=version,
                user=actor,
                content_hash=version.content_hash,
                ip_address=getattr(meta, "ip_address", None),
            )
            PolicyRecipient.objects.filter(pk=recipient.pk).update(status=RecipientStatus.ACKNOWLEDGED)
            record_event(
                category=Category.DISTRIBUTION,
                action="ACK_RECORDED",
                actor=actor,
                resource_type="policy_version",
                resource_id=version.pk,
                policy_version_id=version.pk,
                changes={"content_hash": version.content_hash},
                request_meta=meta,
            )
            return ack
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.DISTRIBUTION,
            action="ACK_RECORDED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="policy_recipient",
            resource_id=recipient_id,
        )
        raise


# ------------------------------------------------------------------ statistics


def ack_summary(version) -> dict:
    rows = PolicyRecipient.objects.filter(version=version).exclude(status=RecipientStatus.CANCELLED)
    counts = rows.aggregate(
        total=Count("pk"), done=Count("pk", filter=Q(status=RecipientStatus.ACKNOWLEDGED))
    )
    total, done = counts["total"], counts["done"]
    rate = round(done * 100 / total, 2) if total else 0.0
    return {"total": total, "acknowledged": done, "pending": total - done, "rate": rate}


def ack_by_department(version) -> list[dict]:
    rows = (
        PolicyRecipient.objects.filter(version=version)
        .exclude(status=RecipientStatus.CANCELLED)
        .values("user__department__name")
        .annotate(total=Count("pk"), done=Count("pk", filter=Q(status=RecipientStatus.ACKNOWLEDGED)))
        .order_by("user__department__name")
    )
    return [
        {
            "department": r["user__department__name"] or "Chưa có phòng ban",
            "total": r["total"],
            "done": r["done"],
            "rate": round(r["done"] * 100 / r["total"], 2) if r["total"] else 0.0,
        }
        for r in rows
    ]
