"""Dashboard numbers (FR-08.01..04, FR-08.09). Everything is computed from the database on each
request; the scope follows the user's permissions, never a role name (API_SPECIFICATION §3.2)."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import SECURITY_CATEGORIES, AuditLog
from apps.distribution.models import PolicyRecipient, RecipientStatus
from apps.policies.models import Policy, PolicyStatus, PolicyVersion, VersionStatus

ORGANIZATION, OWNED, ASSIGNED, ACCOUNTS = "ORGANIZATION", "OWNED", "ASSIGNED", "ACCOUNTS"
ACTIVITY_DAYS = (7, 90, 30)  # min, max, default
ACK_LIMIT = (1, 50, 10)


def scope_of(user) -> str | None:
    if user.has_perm("policies.view_all_policies") or user.has_perm("policies.manage_any_policy"):
        return ORGANIZATION
    if user.has_perm("policies.add_policy"):
        return OWNED
    if user.has_perm("workflow.perform_review"):
        return ASSIGNED
    if user.has_perm("accounts.view_user"):
        return ACCOUNTS
    return None


def scoped_policies(user, scope: str | None = None):
    scope = scope or scope_of(user)
    if scope == ORGANIZATION:
        return Policy.objects.all()
    if scope == OWNED:
        return Policy.objects.filter(Q(owner=user) | Q(created_by=user))
    if scope == ASSIGNED:
        return Policy.objects.filter(versions__review_requests__assignments__reviewer=user).distinct()
    return Policy.objects.none()


def _versions(policies):
    return PolicyVersion.objects.filter(policy__in=policies.values("pk"))


def summary(user, today=None) -> dict:
    today = today or timezone.localdate()
    scope = scope_of(user)
    data = {"scope": scope, "generated_at": timezone.localtime().isoformat()}
    if scope == ACCOUNTS:
        data["accounts"] = {
            "total": User.objects.filter(is_system=False).count(),
            "active": User.objects.filter(is_system=False, is_active=True).count(),
            "locked": User.objects.filter(is_system=False, is_locked=True).count(),
        }
        return data
    policies = scoped_policies(user, scope)
    versions = _versions(policies)
    soon = today + timedelta(days=settings.REVIEW_WARNING_DAYS)
    active = policies.filter(status=PolicyStatus.ACTIVE)
    data["counts"] = {
        "total": policies.exclude(status=PolicyStatus.ARCHIVED).count(),
        "effective": active.count(),
        "draft": versions.filter(status__in=[VersionStatus.DRAFT, VersionStatus.REVISION_REQUIRED]).count(),
        "pending_review": versions.filter(status=VersionStatus.PENDING_REVIEW).count(),
        "pending_approval": versions.filter(status=VersionStatus.PENDING_APPROVAL).count(),
        "review_due_soon": active.filter(next_review_date__gte=today, next_review_date__lte=soon).count(),
        "review_overdue": active.filter(next_review_date__lt=today).count(),
        "withdrawn": policies.filter(status=PolicyStatus.WITHDRAWN).count(),
    }
    return data


def _by(user, field_label, field_name) -> dict:
    policies = scoped_policies(user).exclude(status=PolicyStatus.ARCHIVED)
    rows = (
        policies.values(field_label)
        .annotate(
            effective=Count("pk", filter=Q(status=PolicyStatus.ACTIVE), distinct=True),
            other=Count("pk", filter=~Q(status=PolicyStatus.ACTIVE), distinct=True),
        )
        .order_by(field_label)
    )
    return {
        "labels": [r[field_label] for r in rows],
        "series": [
            {"name": "Đang hiệu lực", "data": [r["effective"] for r in rows]},
            {"name": "Khác", "data": [r["other"] for r in rows]},
        ],
    }


def by_category(user) -> dict:
    return _by(user, "category__name", "category")


def by_department(user) -> dict:
    return _by(user, "owner_department__name", "owner_department")


def ack_rate(user, limit: int = ACK_LIMIT[2]) -> dict:
    """EFFECTIVE versions only; cancelled recipients are not counted."""
    versions = (
        _versions(scoped_policies(user)).filter(status=VersionStatus.EFFECTIVE).select_related("policy")
    )
    recipients = PolicyRecipient.objects.filter(version__in=versions.values("pk")).exclude(
        status=RecipientStatus.CANCELLED
    )
    per_version = {
        r["version"]: r
        for r in recipients.values("version").annotate(
            total=Count("pk"), done=Count("pk", filter=Q(status=RecipientStatus.ACKNOWLEDGED))
        )
    }
    items = []
    for v in versions:
        stat = per_version.get(v.pk, {"total": 0, "done": 0})
        items.append(
            {
                "policy_code": v.policy.code,
                "version": v.label,
                "recipients": stat["total"],
                "acknowledged": stat["done"],
                "rate": round(stat["done"] / stat["total"], 4) if stat["total"] else 0.0,
            }
        )
    items.sort(key=lambda i: (i["rate"], i["policy_code"]))
    total = sum(i["recipients"] for i in items)
    done = sum(i["acknowledged"] for i in items)
    by_department = [
        {
            "department": r["user__department__name"] or "(không có phòng ban)",
            "recipients": r["total"],
            "acknowledged": r["done"],
            "rate": round(r["done"] / r["total"], 4) if r["total"] else 0.0,
        }
        for r in recipients.values("user__department__name")
        .annotate(total=Count("pk"), done=Count("pk", filter=Q(status=RecipientStatus.ACKNOWLEDGED)))
        .order_by("user__department__name")
    ]
    return {
        "items": items[:limit],
        "overall": {
            "recipients": total,
            "acknowledged": done,
            "rate": round(done / total, 4) if total else 0.0,
        },
        "by_department": by_department,
    }


def activity(user, days: int = ACTIVITY_DAYS[2], today=None) -> dict:
    """Business events per day (audit entries other than AUTH/ACCESS)."""
    today = today or timezone.localdate()
    start = today - timedelta(days=days - 1)
    tz = timezone.get_current_timezone()
    since = timezone.make_aware(datetime.combine(start, time.min), tz)
    entries = AuditLog.objects.filter(timestamp__gte=since).exclude(
        category__in=[c.value for c in SECURITY_CATEGORIES]
    )
    scope = scope_of(user)
    if scope != ORGANIZATION:
        entries = entries.filter(policy_version_id__in=_versions(scoped_policies(user, scope)).values("pk"))
    counts = {
        r["day"]: r["n"]
        for r in entries.annotate(day=TruncDate("timestamp")).values("day").annotate(n=Count("pk"))
    }
    labels = [start + timedelta(days=i) for i in range(days)]
    return {
        "labels": [d.isoformat() for d in labels],
        "series": [{"name": "Sự kiện nghiệp vụ", "data": [counts.get(d, 0) for d in labels]}],
    }
