"""Create and read in-app notifications. `notify` runs inside the caller's transaction so a
rolled-back workflow step leaves no notification behind."""

import logging
from collections.abc import Iterable

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Notification

logger = logging.getLogger(__name__)


def notify(
    recipients: Iterable,
    *,
    kind: str,
    title: str,
    body: str = "",
    link_path: str = "",
    exclude=None,
    email: bool = False,
):
    """One notification per distinct, active recipient; the acting user is skipped via `exclude`.
    With `email=True` (and EMAIL_ENABLED) a mail is sent after the surrounding transaction commits;
    a mail failure never affects the business action (NFR-REL.02)."""
    seen = set()
    created = []
    for user in recipients:
        if user is None or user.pk in seen or (exclude is not None and user.pk == exclude.pk):
            continue
        if not user.is_active or getattr(user, "is_system", False):
            continue
        seen.add(user.pk)
        created.append(
            Notification(recipient=user, kind=kind, title=title[:200], body=body, link_path=link_path[:300])
        )
    created = Notification.objects.bulk_create(created)
    if email and settings.EMAIL_ENABLED and created:
        ids = [n.pk for n in created]
        transaction.on_commit(lambda: send_emails(ids))
    return created


def send_emails(notification_ids) -> None:
    from apps.audit.models import Category, Result
    from apps.audit.services import record_event

    for item in Notification.objects.filter(pk__in=notification_ids).select_related("recipient"):
        address = item.recipient.email
        if not address:
            continue
        text = (chr(10) * 2).join(
            p for p in (item.body, f"{settings.SITE_BASE_URL.rstrip(chr(47))}{item.link_path}".strip()) if p
        )
        try:
            send_mail(item.title, text, None, [address], fail_silently=False)
        except Exception as exc:  # noqa: BLE001 - any transport error must be contained and audited
            error = type(exc).__name__
            Notification.objects.filter(pk=item.pk).update(email_error=error)
            logger.warning("Email notification %s failed: %s", item.pk, error)
            record_event(
                category=Category.DISTRIBUTION,
                action="NOTIFICATION_FAILED",
                result=Result.FAILURE,
                resource_type="notification",
                resource_id=item.pk,
                changes={"kind": item.kind, "recipient_id": item.recipient_id},
                failure_reason=error,
            )
        else:
            Notification.objects.filter(pk=item.pk).update(emailed_at=timezone.now())


def unread_count(user) -> int:
    if not user.is_authenticated:
        return 0
    return Notification.objects.filter(recipient=user, is_read=False).count()


def mark_read(user, pk: int) -> bool:
    return bool(
        Notification.objects.filter(pk=pk, recipient=user, is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
    )


def mark_all_read(user) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).update(
        is_read=True, read_at=timezone.now()
    )
