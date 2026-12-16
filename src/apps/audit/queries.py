"""Read access to the audit log (FR-07.07, BR-07.03): who may see which entries, and filtering."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from django.utils import timezone

from .models import SECURITY_CATEGORIES, AuditLog


def visible_entries(user):
    """Auditor (`view_auditlog`) sees everything; a holder of only `view_security_log`
    (Administrator) sees authentication and access events; anyone else sees nothing."""
    if not user.is_authenticated:
        return AuditLog.objects.none()
    if user.has_perm("audit.view_auditlog"):
        return AuditLog.objects.all()
    if user.has_perm("audit.view_security_log"):
        return AuditLog.objects.filter(category__in=[c.value for c in SECURITY_CATEGORIES])
    return AuditLog.objects.none()


def apply_filters(qs, data: dict):
    """`data` is the cleaned filter form. Dates are interpreted in the local (Vietnam) time zone."""
    tz = timezone.get_current_timezone()
    if data.get("date_from"):
        qs = qs.filter(timestamp__gte=datetime.combine(data["date_from"], time.min, tzinfo=tz))
    if data.get("date_to"):
        qs = qs.filter(
            timestamp__lt=datetime.combine(data["date_to"] + timedelta(days=1), time.min, tzinfo=tz)
        )
    if data.get("actor"):
        qs = qs.filter(actor_username__icontains=data["actor"])
    for field in ("category", "result", "resource_type"):
        if data.get(field):
            qs = qs.filter(**{field: data[field]})
    if data.get("action"):
        qs = qs.filter(action__icontains=data["action"])
    if data.get("resource_id"):
        qs = qs.filter(resource_id=data["resource_id"])
    if data.get("policy_version"):
        qs = qs.filter(policy_version_id=data["policy_version"])
    return qs.order_by("-sequence")
