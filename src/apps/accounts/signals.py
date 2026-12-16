"""Audit authentication events (FR-07.01). Passwords never reach the audit log:
only the attempted username is stored (credentials are filtered by Django)."""

from axes.signals import user_locked_out
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from apps.audit.models import Category, Result
from apps.audit.services import record_event
from apps.core.request_meta import RequestMeta


def _meta(request):
    return RequestMeta.from_request(request) if request is not None else None


@receiver(user_logged_in, dispatch_uid="audit_login_success")
def on_login(sender, request, user, **kwargs):
    record_event(
        category=Category.AUTH,
        action="LOGIN_SUCCESS",
        actor=user,
        resource_type="user",
        resource_id=user.pk,
        request_meta=_meta(request),
    )


@receiver(user_login_failed, dispatch_uid="audit_login_failure")
def on_login_failed(sender, credentials, request=None, **kwargs):
    username = str((credentials or {}).get("username", ""))[:150]
    record_event(
        category=Category.AUTH,
        action="LOGIN_FAILURE",
        result=Result.FAILURE,
        actor=None,
        resource_type="user",
        changes={"username": username},
        failure_reason="INVALID_CREDENTIALS_OR_ACCOUNT_DISABLED",
        request_meta=_meta(request),
    )


@receiver(user_logged_out, dispatch_uid="audit_logout")
def on_logout(sender, request, user, **kwargs):
    if user is None:
        return
    record_event(
        category=Category.AUTH,
        action="LOGOUT",
        actor=user,
        resource_type="user",
        resource_id=user.pk,
        request_meta=_meta(request),
    )


@receiver(user_locked_out, dispatch_uid="audit_axes_lockout")
def on_locked_out(sender, request=None, username=None, ip_address=None, **kwargs):
    username = str(username or "")[:150]
    user = get_user_model().objects.filter(username=username).only("pk").first()
    record_event(
        category=Category.AUTH,
        action="ACCOUNT_LOCKED",
        result=Result.FAILURE,
        actor=None,
        resource_type="user",
        resource_id=user.pk if user else None,
        changes={"username": username, "mechanism": "AUTO_LOCKOUT", "duration_minutes": 15},
        failure_reason="TOO_MANY_FAILED_LOGINS",
        request_meta=_meta(request),
    )
