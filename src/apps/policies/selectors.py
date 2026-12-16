"""Read-side scoping (RBAC_MATRIX §4). Everything a user may see goes through here, so a
policy outside the user's scope is indistinguishable from a missing one (404, TH-14).

Phase 4 rules (extended in Phase 5/6 with assigned reviewers/approvers and recipients):
  * `policies.view_all_policies` (Auditor): everything, read-only.
  * Owner or creator: their policies and versions in every state.
  * Everyone else: the EFFECTIVE version of ACTIVE policies that apply to them
    (applies_to_all or their department in scope). CONFIDENTIAL policies are excluded
    until distribution recipients exist (Phase 6) - deny by default.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db.models import Q

from .models import Classification, Policy, PolicyCategory, PolicyStatus, PolicyVersion, VersionStatus

User = get_user_model()

SORTS = {
    "code": "code",
    "-code": "-code",
    "updated": "updated_at",
    "-updated": "-updated_at",
    "review": "next_review_date",
}
DEFAULT_SORT = "-updated_at"


def can_view_all(user) -> bool:
    return user.is_authenticated and user.has_perm("policies.view_all_policies")


def _in_scope_q(user) -> Q:
    q = Q(status=PolicyStatus.ACTIVE, current_version__isnull=False) & ~Q(
        current_version__classification=Classification.CONFIDENTIAL
    )
    audience = Q(applies_to_all=True)
    if user.department_id:
        audience |= Q(scope_departments=user.department_id)
    return q & audience


def _participant_q(user) -> Q:
    """Versions a user takes part in: assigned reviewer, assigned approver, or a publisher looking at
    versions that are ready for / past publication (RBAC_MATRIX §4)."""
    from apps.workflow.models import ApprovalRequest, ReviewAssignment

    q = Q(pk__in=ReviewAssignment.objects.filter(reviewer=user).values("review_request__version_id"))
    q |= Q(pk__in=ApprovalRequest.objects.filter(approver=user).values("version_id"))
    from apps.distribution.models import PolicyRecipient

    q |= Q(pk__in=PolicyRecipient.objects.filter(user=user).values("version_id"))
    if user.has_perm("workflow.publish_version"):
        q |= Q(status__in=[VersionStatus.APPROVED, VersionStatus.PUBLISHED])
    return q


def visible_policies(user):
    if not user.is_authenticated:
        return Policy.objects.none()
    if can_view_all(user):
        return Policy.objects.all()
    participating = PolicyVersion.objects.filter(_participant_q(user)).values("policy_id")
    return Policy.objects.filter(
        Q(owner=user) | Q(created_by=user) | Q(pk__in=participating) | _in_scope_q(user)
    ).distinct()


def visible_versions(user):
    if not user.is_authenticated:
        return PolicyVersion.objects.none()
    if can_view_all(user):
        return PolicyVersion.objects.all()
    own = Q(policy__owner=user) | Q(policy__created_by=user) | Q(created_by=user)
    scoped = Q(status=VersionStatus.EFFECTIVE, policy__in=Policy.objects.filter(_in_scope_q(user)))
    return PolicyVersion.objects.filter(own | scoped | _participant_q(user)).distinct()


def is_author_or_owner(user, version) -> bool:
    return user.pk in (version.created_by_id, version.policy.owner_id)


def policy_list(user, *, q="", category="", status="", department="", classification="", sort=""):
    qs = visible_policies(user).select_related("category", "owner_department", "owner", "current_version")
    qs = qs.prefetch_related("versions")
    if q:
        seen = visible_versions(user)
        qs = qs.filter(
            Q(code__icontains=q)
            | Q(pk__in=seen.filter(Q(title__icontains=q) | Q(content__icontains=q)).values("policy_id"))
        )
    if category:
        qs = qs.filter(category__code=category)
    if status in PolicyStatus.values:
        qs = qs.filter(status=status)
    if department:
        qs = qs.filter(owner_department__code=department)
    if classification in Classification.values:
        qs = qs.filter(
            pk__in=visible_versions(user).filter(classification=classification).values("policy_id")
        )
    return qs.order_by(SORTS.get(sort, DEFAULT_SORT), "code")


def get_visible_policy(user, pk):
    return (
        visible_policies(user)
        .filter(pk=pk)
        .select_related("category", "owner", "owner_department", "current_version")
        .first()
    )


def get_visible_version(user, pk):
    return (
        visible_versions(user).filter(pk=pk).select_related("policy", "policy__owner", "created_by").first()
    )


def versions_of(user, policy):
    return visible_versions(user).filter(policy=policy).order_by("-major", "-minor", "-revision")


def active_categories():
    return PolicyCategory.objects.filter(is_active=True).order_by("name")


def users_with_perm(app_label: str, codename: str, include_pk=None):
    """Active, usable users holding a permission directly or through a role."""
    perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename)
    qualifies = Q(is_active=True, is_locked=False, is_system=False) & (
        Q(groups__permissions__in=perm) | Q(user_permissions__in=perm)
    )
    if include_pk is not None:
        qualifies |= Q(pk=include_pk)
    return User.objects.filter(qualifies).distinct().order_by("username")


def eligible_owners(include_pk=None):
    """Users that may author drafts; `include_pk` keeps the current owner selectable."""
    return users_with_perm("policies", "change_policyversion", include_pk)


def policy_activity(policy, limit=200):
    """FR-02.11: audit events of the policy and of its versions, newest first.
    Workflow transitions are added to this timeline in Phase 5."""
    from apps.audit.models import AuditLog

    version_ids = list(policy.versions.values_list("pk", flat=True))
    return AuditLog.objects.filter(
        Q(resource_type="policy", resource_id=str(policy.pk)) | Q(policy_version_id__in=version_ids)
    ).order_by("-sequence")[:limit]


def can_see_activity(user, policy) -> bool:
    return (
        can_view_all(user)
        or user.pk in (policy.owner_id, policy.created_by_id)
        or user.has_perm("policies.manage_any_policy")
    )
