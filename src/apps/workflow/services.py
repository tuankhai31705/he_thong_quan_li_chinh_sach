"""Workflow-side services that are not state transitions (review comments, FR-03.03)."""

from django.db import transaction

from apps.audit.models import Category
from apps.audit.services import record_event
from apps.core.audit_helpers import record_denied
from apps.core.exceptions import BusinessRuleViolation, ErrorCode

from .models import AssignmentStatus, ReviewAssignment, ReviewComment, ReviewStatus


def add_review_comment(actor, assignment, body: str, section_ref: str = "", *, meta=None) -> ReviewComment:
    """Only the assigned reviewer of the open round may comment, while the version is PENDING_REVIEW."""
    try:
        text = (body or "").strip()
        if not text or len(text) > 4000:
            raise BusinessRuleViolation(ErrorCode.VALIDATION_ERROR, "Nhận xét bắt buộc, tối đa 4000 ký tự.")
        with transaction.atomic():
            locked = (
                ReviewAssignment.objects.select_for_update()
                .select_related("review_request__version")
                .get(pk=assignment.pk)
            )
            request = locked.review_request
            if locked.reviewer_id != actor.pk or not actor.has_perm("workflow.perform_review"):
                raise BusinessRuleViolation(
                    ErrorCode.PERMISSION_DENIED, "Bạn không phải người thẩm định được giao."
                )
            if request.status != ReviewStatus.OPEN or locked.status != AssignmentStatus.PENDING:
                raise BusinessRuleViolation(ErrorCode.INVALID_TRANSITION, "Lượt thẩm định đã đóng.")
            comment = ReviewComment.objects.create(
                review_request=request,
                assignment=locked,
                author=actor,
                body=text,
                section_ref=(section_ref or "")[:100],
                kind=ReviewComment.Kind.COMMENT,
            )
            record_event(
                category=Category.WORKFLOW,
                action="REVIEW_COMMENT_ADDED",
                actor=actor,
                resource_type="policy_version",
                resource_id=request.version_id,
                policy_version_id=request.version_id,
                changes={"round": request.round, "length": len(text)},
                request_meta=meta,
            )
        return comment
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.WORKFLOW,
            action="REVIEW_COMMENT_ADDED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="review_assignment",
            resource_id=assignment.pk,
        )
        raise
