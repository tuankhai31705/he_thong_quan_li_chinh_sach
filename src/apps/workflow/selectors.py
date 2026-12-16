from django.db.models import Prefetch

from apps.policies import selectors as policy_selectors

from .models import ApprovalRequest, ReviewAssignment, ReviewRequest, WorkflowTransition


def assignments_for(user):
    return (
        ReviewAssignment.objects.filter(reviewer=user)
        .select_related("review_request__version__policy")
        .order_by("status", "-review_request__created_at")
    )


def approvals_for(user):
    return (
        ApprovalRequest.objects.filter(approver=user)
        .select_related("version__policy")
        .order_by("status", "-created_at")
    )


def can_see_history(user, version) -> bool:
    if (
        policy_selectors.can_view_all(user)
        or policy_selectors.is_author_or_owner(user, version)
        or user.has_perm("policies.manage_any_policy")
    ):
        return True
    return (
        ReviewAssignment.objects.filter(reviewer=user, review_request__version=version).exists()
        or ApprovalRequest.objects.filter(approver=user, version=version).exists()
        or version.contributors.filter(user=user).exists()
    )


def history(version) -> dict:
    """FR-03.09: review rounds, approval decisions and the state-change log of a version."""
    rounds = (
        ReviewRequest.objects.filter(version=version)
        .prefetch_related(
            Prefetch("assignments", queryset=ReviewAssignment.objects.select_related("reviewer")),
            "comments__author",
        )
        .select_related("requested_by")
    )
    approvals = ApprovalRequest.objects.filter(version=version).select_related("approver", "requested_by")
    decisions = {a.pk: getattr(a, "decision", None) for a in approvals}
    for approval in approvals:
        approval.decision_record = decisions.get(approval.pk)
    transitions = WorkflowTransition.objects.filter(version=version).select_related("actor")
    return {"rounds": rounds, "approvals": approvals, "transitions": transitions}
