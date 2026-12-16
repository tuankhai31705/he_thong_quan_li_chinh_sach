"""Append WorkflowTransition rows. Kept free of engine imports so `policies.services`
can record creation (T01) without a circular import."""

from apps.core.request_meta import current_request_id

from .models import WorkflowTransition


def record_transition(
    *, version, action: str, from_status: str, to_status: str, actor=None, comment: str = ""
):
    return WorkflowTransition.objects.create(
        policy_id=version.policy_id,
        version=version,
        action=action,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        comment=comment[:4000],
        request_id=current_request_id.get(),
    )
