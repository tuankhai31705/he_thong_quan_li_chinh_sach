"""Record DENIED/FAILURE events outside the (rolled back) business transaction."""

from apps.audit.models import Result
from apps.audit.services import record_event
from apps.core.exceptions import BusinessRuleViolation


def record_denied(*, category: str, action: str, actor, error: BusinessRuleViolation, meta=None, **resource):
    record_event(
        category=category,
        action=action,
        result=Result.DENIED,
        actor=actor,
        failure_reason=f"{error.code}: {error.message}"[:500],
        request_meta=meta,
        **resource,
    )


def denied_on_violation(action: str, resource_type: str, category: str = "ADMIN", policy_version_arg=False):
    """Decorator for services ``f(actor, target, *args, meta=None, **kw)``: when the service
    raises BusinessRuleViolation, record a DENIED event outside the rolled-back transaction."""
    from functools import wraps

    def decorator(func):
        @wraps(func)
        def wrapper(actor, target=None, *args, meta=None, **kwargs):
            try:
                return func(actor, target, *args, meta=meta, **kwargs)
            except BusinessRuleViolation as error:
                extra = {}
                if policy_version_arg and getattr(target, "pk", None):
                    extra["policy_version_id"] = target.pk
                record_denied(
                    category=category,
                    action=action,
                    actor=actor,
                    error=error,
                    meta=meta,
                    resource_type=resource_type,
                    resource_id=getattr(target, "pk", None),
                    **extra,
                )
                raise

        return wrapper

    return decorator
