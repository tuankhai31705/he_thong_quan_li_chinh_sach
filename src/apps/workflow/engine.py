"""Workflow Engine: the only code allowed to change `PolicyVersion.status` (AGENTS §2, BR-03.07).

`perform_transition` locks Policy then Version, checks (in this order) source state, RBAC,
object-level role, SoD and guards, applies the change with ONE UPDATE (so DB triggers see a
legal transition), appends WorkflowTransition + audit event + notifications in the same
transaction. Any violation raises BusinessRuleViolation; the DENIED audit event (and, for hash
mismatches, an INTEGRITY event) is written afterwards in its own transaction.

Implemented here: T03-T15, T17, T18 (WORKFLOW_DESIGN §5). T16 (new version) lives in
policies.services.create_new_version; T01/T02 live in policies.services (ADR-025).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.models import Category, Result
from apps.audit.services import record_event
from apps.core.audit_helpers import record_denied
from apps.core.dates import add_months
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.hashing import hmac_sha256_hex
from apps.distribution import services as distribution
from apps.notifications.services import notify
from apps.policies.integrity import compute_content_hash
from apps.policies.models import Policy, PolicyVersion, VersionStatus

from .history import record_transition
from .models import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    AssignmentStatus,
    ReviewAssignment,
    ReviewComment,
    ReviewRequest,
    ReviewStatus,
)

User = get_user_model()
logger = logging.getLogger(__name__)
S = VersionStatus
MAX_TEXT = 4000


# ------------------------------------------------------------------ definitions


@dataclass(frozen=True)
class TransitionSpec:
    id: str
    action: str
    sources: tuple[str, ...]
    permission: str
    event: str
    label: str
    role: str  # "author" | "reviewer" | "approver" | "any"
    handler: Callable[[Ctx], Outcome] = field(repr=False, compare=False, default=None)


@dataclass
class Ctx:
    actor: Any
    policy: Policy
    version: PolicyVersion
    payload: dict
    spec: TransitionSpec


@dataclass
class Outcome:
    to_status: str
    fields: dict = field(default_factory=dict)
    changes: dict = field(default_factory=dict)
    comment: str = ""
    extra_events: list = field(default_factory=list)  # (action, changes)
    record_action: str | None = None  # history row name when it differs from the spec (T11 -> activate)
    record_from: str | None = None


# ------------------------------------------------------------------ helpers


def _deny(code: str, message: str):
    raise BusinessRuleViolation(code, message)


def author_ids(version) -> set[int]:
    """authors(v) = creator + everyone who saved content of v (WORKFLOW_DESIGN §4)."""
    ids = set(version.contributors.values_list("user_id", flat=True))
    ids.add(version.created_by_id)
    return ids


def reviewer_ids(version) -> set[int]:
    return set(
        ReviewAssignment.objects.filter(review_request__version=version).values_list("reviewer_id", flat=True)
    )


def author_or_owner(user, version) -> bool:
    return user.pk in author_ids(version) or user.pk == version.policy.owner_id


def stakeholders(version):
    return User.objects.filter(pk__in=author_ids(version) | {version.policy.owner_id})


def current_hash(version) -> str:
    return compute_content_hash(version)


def _clean_text(value, *, required: bool, what: str) -> str:
    text = (value or "").strip()
    if required and not text:
        _deny(ErrorCode.VALIDATION_ERROR, f"{what} là bắt buộc.")
    if len(text) > MAX_TEXT:
        _deny(ErrorCode.VALIDATION_ERROR, f"{what} tối đa {MAX_TEXT} ký tự.")
    return text


def _require_author_or_owner(ctx: Ctx) -> None:
    if not author_or_owner(ctx.actor, ctx.version):
        _deny(
            ErrorCode.PERMISSION_DENIED, "Chỉ tác giả hoặc người phụ trách mới thực hiện được thao tác này."
        )


def _usable(user) -> bool:
    return user.is_active and not user.is_locked and not user.is_system


def _open_review(version) -> ReviewRequest | None:
    return ReviewRequest.objects.filter(version=version, status=ReviewStatus.OPEN).first()


def _my_pending_assignment(ctx: Ctx):
    request = _open_review(ctx.version)
    assignment = (
        ReviewAssignment.objects.filter(review_request=request, reviewer=ctx.actor).first()
        if request
        else None
    )
    if request is None or assignment is None:
        _deny(ErrorCode.PERMISSION_DENIED, "Bạn không phải người thẩm định được giao trong lượt này.")
    if assignment.status != AssignmentStatus.PENDING:
        _deny(ErrorCode.ALREADY_PROCESSED, "Bạn đã xử lý yêu cầu thẩm định này.")
    return request, assignment


def _link(version) -> str:
    return f"/versions/{version.pk}/"


def _signature(version_id, content_hash, decision, decider_id, decided_at) -> str:
    stamp = decided_at.astimezone(UTC).isoformat()
    message = f"v1|{version_id}|{content_hash}|{decision}|{decider_id}|{stamp}"
    return hmac_sha256_hex(settings.APPROVAL_HMAC_KEY, message)


def verify_decision_signature(decision: ApprovalDecision) -> bool:
    from apps.core.hashing import constant_time_equals

    expected = _signature(
        decision.approval_request.version_id,
        decision.content_hash,
        decision.decision,
        decision.decided_by_id,
        decision.decided_at,
    )
    return constant_time_equals(expected, decision.signature)


# ------------------------------------------------------------------ handlers


def _t03_submit_review(ctx: Ctx) -> Outcome:
    _require_author_or_owner(ctx)
    v = ctx.version
    reviewers = list(ctx.payload.get("reviewers") or [])
    if not reviewers:
        _deny(ErrorCode.VALIDATION_ERROR, "Chọn ít nhất một người thẩm định.")
    if _open_review(v):
        _deny(ErrorCode.CONFLICT, "Đang có yêu cầu thẩm định chưa đóng.")
    if not all((v.title.strip(), v.purpose.strip(), v.scope_text.strip(), v.content.strip())):
        _deny(ErrorCode.VALIDATION_ERROR, "Phiên bản chưa đủ nội dung bắt buộc để gửi thẩm định.")
    if not ctx.policy.applies_to_all and not ctx.policy.scope_departments.exists():
        _deny(ErrorCode.VALIDATION_ERROR, "Chính sách chưa có phạm vi áp dụng.")
    authors = author_ids(v)
    unique = {r.pk: r for r in reviewers}
    for reviewer in unique.values():
        if reviewer.pk in authors:
            _deny(
                ErrorCode.SOD_VIOLATION,
                f"{reviewer.username} là tác giả của phiên bản nên không thể thẩm định (SOD-01).",
            )
        if not _usable(reviewer) or not reviewer.has_perm("workflow.perform_review"):
            _deny(ErrorCode.VALIDATION_ERROR, f"{reviewer.username} không có quyền thẩm định.")
    digest = current_hash(v)
    round_no = (v.review_requests.order_by("-round").values_list("round", flat=True).first() or 0) + 1
    request = ReviewRequest.objects.create(
        version=v, round=round_no, submitted_hash=digest, requested_by=ctx.actor
    )
    for reviewer in unique.values():
        assignment = ReviewAssignment.objects.create(review_request=request, reviewer=reviewer)
        notify(
            [reviewer],
            kind="REVIEW_REQUESTED",
            title=f"Yêu cầu thẩm định {ctx.policy.code} v{v.label}",
            link_path=f"/workflow/reviews/{assignment.pk}/",
        )
    return Outcome(
        S.PENDING_REVIEW,
        fields={"content_hash": digest},
        changes={
            "round": round_no,
            "reviewers": sorted(r.username for r in unique.values()),
            "submitted_hash": digest,
        },
    )


def _t04_request_revision(ctx: Ctx) -> Outcome:
    request, assignment = _my_pending_assignment(ctx)
    reason = _clean_text(ctx.payload.get("comment"), required=True, what="Lý do yêu cầu chỉnh sửa")
    now = timezone.now()
    assignment.status = AssignmentStatus.CHANGES_REQUESTED
    assignment.decided_at = now
    assignment.save(update_fields=["status", "decided_at"])
    ReviewComment.objects.create(
        review_request=request,
        assignment=assignment,
        author=ctx.actor,
        body=reason,
        kind=ReviewComment.Kind.CHANGE_REQUEST,
        section_ref=(ctx.payload.get("section_ref") or "")[:100],
    )
    request.assignments.filter(status=AssignmentStatus.PENDING).update(
        status=AssignmentStatus.CANCELLED, decided_at=now
    )
    request.status = ReviewStatus.CHANGES_REQUESTED
    request.closed_at = now
    request.save(update_fields=["status", "closed_at"])
    notify(
        stakeholders(ctx.version),
        kind="REVIEW_CHANGES_REQUESTED",
        title=f"{ctx.policy.code} v{ctx.version.label}: yêu cầu chỉnh sửa",
        body=reason,
        link_path=_link(ctx.version),
        exclude=ctx.actor,
    )
    return Outcome(S.REVISION_REQUIRED, changes={"round": request.round}, comment=reason)


def _t05_complete_review(ctx: Ctx) -> Outcome:
    request, assignment = _my_pending_assignment(ctx)
    note = _clean_text(ctx.payload.get("comment"), required=False, what="Nhận xét")
    digest = current_hash(ctx.version)
    if digest != request.submitted_hash:
        _deny(ErrorCode.INTEGRITY_MISMATCH, "Nội dung hiện tại khác với nội dung đã gửi thẩm định.")
    now = timezone.now()
    assignment.status = AssignmentStatus.COMPLETED
    assignment.decided_at = now
    assignment.save(update_fields=["status", "decided_at"])
    if note:
        ReviewComment.objects.create(
            review_request=request,
            assignment=assignment,
            author=ctx.actor,
            body=note,
            kind=ReviewComment.Kind.COMPLETION,
        )
    if request.assignments.filter(status=AssignmentStatus.PENDING).exists():
        # Not the last reviewer: the version stays PENDING_REVIEW.
        return Outcome(S.PENDING_REVIEW, changes={"round": request.round, "complete": False}, comment=note)
    request.status = ReviewStatus.COMPLETED
    request.closed_at = now
    request.save(update_fields=["status", "closed_at"])
    notify(
        stakeholders(ctx.version),
        kind="REVIEW_FINISHED",
        title=f"{ctx.policy.code} v{ctx.version.label}: đã thẩm định xong",
        link_path=_link(ctx.version),
        exclude=ctx.actor,
    )
    return Outcome(
        S.REVIEWED,
        fields={"reviewed_hash": digest, "reviewed_at": now},
        changes={"round": request.round, "reviewed_hash": digest, "complete": True},
        comment=note,
        extra_events=[("VERSION_REVIEWED", {"reviewed_hash": digest})],
    )


def _t06_recall_review(ctx: Ctx) -> Outcome:
    _require_author_or_owner(ctx)
    request = _open_review(ctx.version)
    if request is None:
        _deny(ErrorCode.INVALID_TRANSITION, "Không có yêu cầu thẩm định đang mở.")
    if request.assignments.exclude(status=AssignmentStatus.PENDING).exists():
        _deny(ErrorCode.CONFLICT, "Đã có người thẩm định xử lý nên không thể thu hồi.")
    now = timezone.now()
    pending = list(request.assignments.select_related("reviewer"))
    request.assignments.update(status=AssignmentStatus.CANCELLED, decided_at=now)
    request.status = ReviewStatus.CANCELLED
    request.closed_at = now
    request.save(update_fields=["status", "closed_at"])
    notify(
        [a.reviewer for a in pending],
        kind="REVIEW_RECALLED",
        title=f"{ctx.policy.code} v{ctx.version.label}: yêu cầu thẩm định đã được thu hồi",
        link_path=_link(ctx.version),
        exclude=ctx.actor,
    )
    return Outcome(S.DRAFT, changes={"round": request.round})


def _t06b_reopen_reviewed(ctx: Ctx) -> Outcome:
    _require_author_or_owner(ctx)
    reason = _clean_text(ctx.payload.get("comment"), required=True, what="Lý do mở lại")
    return Outcome(
        S.DRAFT,
        fields={"reviewed_hash": None, "reviewed_at": None, "revision": ctx.version.revision + 1},
        changes={"revision": ctx.version.revision + 1},
        comment=reason,
    )


def _t07_submit_approval(ctx: Ctx) -> Outcome:
    _require_author_or_owner(ctx)
    v = ctx.version
    approver = ctx.payload.get("approver")
    if approver is None:
        _deny(ErrorCode.VALIDATION_ERROR, "Chọn người phê duyệt.")
    if not _usable(approver) or not approver.has_perm("workflow.approve_version"):
        _deny(ErrorCode.VALIDATION_ERROR, "Người được chọn không có quyền phê duyệt.")
    if approver.pk in author_ids(v) | reviewer_ids(v):
        _deny(
            ErrorCode.SOD_VIOLATION, "Người phê duyệt không được là tác giả hoặc người thẩm định (SOD-02/03)."
        )
    if ApprovalRequest.objects.filter(version=v, status=ApprovalStatus.PENDING).exists():
        _deny(ErrorCode.CONFLICT, "Đang có yêu cầu phê duyệt chưa xử lý.")
    digest = current_hash(v)
    if digest != v.reviewed_hash:
        _deny(ErrorCode.INTEGRITY_MISMATCH, "Nội dung hiện tại khác với nội dung đã thẩm định.")
    request = ApprovalRequest.objects.create(
        version=v, approver=approver, requested_by=ctx.actor, requested_hash=digest
    )
    notify(
        [approver],
        kind="APPROVAL_REQUESTED",
        title=f"Yêu cầu phê duyệt {ctx.policy.code} v{v.label}",
        link_path=f"/workflow/approvals/{request.pk}/",
    )
    return Outcome(S.PENDING_APPROVAL, changes={"approver": approver.username, "requested_hash": digest})


def _pending_approval_for(ctx: Ctx) -> ApprovalRequest:
    request = ApprovalRequest.objects.filter(version=ctx.version, status=ApprovalStatus.PENDING).first()
    if request is None:
        _deny(ErrorCode.ALREADY_PROCESSED, "Yêu cầu phê duyệt đã được xử lý.")
    v = ctx.version
    if ctx.actor.pk in author_ids(v) | reviewer_ids(v):  # SoD re-checked at decision time (SOD-02/03)
        _deny(ErrorCode.SOD_VIOLATION, "Tác giả hoặc người thẩm định không được phê duyệt phiên bản này.")
    if request.approver_id != ctx.actor.pk:
        _deny(ErrorCode.PERMISSION_DENIED, "Bạn không phải người phê duyệt được giao.")
    digest = current_hash(v)
    if not (digest == v.reviewed_hash == request.requested_hash):
        _deny(ErrorCode.INTEGRITY_MISMATCH, "Nội dung hiện tại khác với nội dung đã thẩm định.")
    return request


def _decide(ctx: Ctx, decision: str, comment: str) -> tuple[ApprovalRequest, ApprovalDecision]:
    request = _pending_approval_for(ctx)
    now = timezone.now()
    digest = current_hash(ctx.version)
    record = ApprovalDecision.objects.create(
        approval_request=request,
        decision=decision,
        content_hash=digest,
        comment=comment,
        decided_by=ctx.actor,
        decided_at=now,
        signature=_signature(ctx.version.pk, digest, decision, ctx.actor.pk, now),
    )
    request.status = ApprovalStatus.APPROVED if decision == "APPROVED" else ApprovalStatus.REJECTED
    request.closed_at = now
    request.save(update_fields=["status", "closed_at"])
    return request, record


def _t08_approve(ctx: Ctx) -> Outcome:
    comment = _clean_text(ctx.payload.get("comment"), required=False, what="Ý kiến")
    _request, record = _decide(ctx, "APPROVED", comment)
    from django.contrib.auth.models import Permission

    publish = Permission.objects.filter(content_type__app_label="workflow", codename="publish_version")
    publishers = (
        User.objects.filter(is_active=True)
        .filter(Q(groups__permissions__in=publish) | Q(user_permissions__in=publish))
        .distinct()
    )
    notify(
        list(stakeholders(ctx.version)) + list(publishers),
        kind="VERSION_APPROVED",
        title=f"{ctx.policy.code} v{ctx.version.label} đã được phê duyệt",
        link_path=_link(ctx.version),
        exclude=ctx.actor,
    )
    return Outcome(
        S.APPROVED,
        fields={
            "approved_hash": record.content_hash,
            "approved_by": ctx.actor,
            "approved_at": record.decided_at,
        },
        changes={"content_hash": record.content_hash, "signature_prefix": record.signature[:12]},
        comment=comment,
    )


def _t09_reject(ctx: Ctx) -> Outcome:
    reason = _clean_text(ctx.payload.get("comment"), required=True, what="Lý do từ chối")
    _decide(ctx, "REJECTED", reason)
    notify(
        stakeholders(ctx.version),
        kind="VERSION_REJECTED",
        title=f"{ctx.policy.code} v{ctx.version.label} bị từ chối phê duyệt",
        body=reason,
        link_path=_link(ctx.version),
        exclude=ctx.actor,
    )
    return Outcome(S.REJECTED, comment=reason)


def _t10_reopen(ctx: Ctx) -> Outcome:
    _require_author_or_owner(ctx)
    return Outcome(
        S.DRAFT,
        fields={"reviewed_hash": None, "reviewed_at": None, "revision": ctx.version.revision + 1},
        changes={"revision": ctx.version.revision + 1},
    )


def _discard(ctx: Ctx, *, authors_only: bool) -> Outcome:
    if authors_only:
        _require_author_or_owner(ctx)
    reason = _clean_text(ctx.payload.get("comment"), required=True, what="Lý do hủy bỏ")
    now = timezone.now()
    return Outcome(
        S.DISCARDED,
        fields={"discarded_at": now, "discarded_by": ctx.actor, "discard_reason": reason},
        comment=reason,
    )


def _t17_discard(ctx: Ctx) -> Outcome:
    return _discard(ctx, authors_only=True)


def _t18_cancel_approved(ctx: Ctx) -> Outcome:
    outcome = _discard(ctx, authors_only=False)
    approvers = User.objects.filter(
        pk__in=ApprovalRequest.objects.filter(version=ctx.version).values("approver")
    )
    notify(
        list(stakeholders(ctx.version)) + list(approvers),
        kind="VERSION_DISCARDED",
        title=f"{ctx.policy.code} v{ctx.version.label} đã bị hủy bỏ sau phê duyệt",
        body=outcome.comment,
        link_path=_link(ctx.version),
        exclude=ctx.actor,
    )
    return outcome


def _activation_effects(ctx: Ctx, *, effective_date, now) -> tuple[dict, dict]:
    """T12/T13: supersede the previous EFFECTIVE version, point the policy at this one.
    Returns (version fields, audit changes). Runs inside the engine transaction, before the
    status UPDATE of the new version, so the one-EFFECTIVE-per-policy constraint holds."""
    v, policy = ctx.version, ctx.policy
    old = (
        PolicyVersion.objects.select_for_update()
        .filter(policy=policy, status=S.EFFECTIVE)
        .exclude(pk=v.pk)
        .first()
    )
    changes: dict = {"effective_date": effective_date.isoformat()}
    if old is not None:
        PolicyVersion.objects.filter(pk=old.pk).update(
            status=S.SUPERSEDED, superseded_at=now, superseded_by=v, updated_at=now
        )
        cancelled = distribution.cancel_pending_recipients(old)
        record_transition(
            version=old,
            action="supersede",
            from_status=S.EFFECTIVE,
            to_status=S.SUPERSEDED,
            actor=ctx.actor,
            comment=f"Thay thế bởi v{v.label}",
        )
        record_event(
            category=Category.WORKFLOW,
            action="VERSION_SUPERSEDED",
            actor=ctx.actor,
            resource_type="policy_version",
            resource_id=old.pk,
            policy_version_id=old.pk,
            before_state=S.EFFECTIVE,
            after_state=S.SUPERSEDED,
            changes={"transition": "T13", "superseded_by": v.pk, "cancelled_recipients": cancelled},
        )
        changes["superseded_version"] = old.pk
    next_review = add_months(effective_date, policy.review_cycle_months)
    Policy.objects.filter(pk=policy.pk).update(
        status="ACTIVE", current_version=v, next_review_date=next_review, updated_at=now
    )
    changes["next_review_date"] = next_review.isoformat()
    return {"effective_at": now}, changes


def _t11_publish(ctx: Ctx) -> Outcome:
    v, payload = ctx.version, ctx.payload
    if ctx.actor.pk in author_ids(v):
        _deny(ErrorCode.SOD_VIOLATION, "Tác giả không được tự ban hành phiên bản của mình (SOD-04).")
    now, today = timezone.now(), timezone.localdate()
    effective_date = payload.get("effective_date")
    if not isinstance(effective_date, date):
        _deny(ErrorCode.VALIDATION_ERROR, "Ngày hiệu lực là bắt buộc.")
    if effective_date < today:
        _deny(ErrorCode.VALIDATION_ERROR, "Ngày hiệu lực không được ở quá khứ.")
    ack_due = payload.get("ack_due_date")
    if ack_due is not None and (not isinstance(ack_due, date) or ack_due < effective_date):
        _deny(ErrorCode.VALIDATION_ERROR, "Hạn xác nhận phải từ ngày hiệu lực trở đi.")
    note = _clean_text(payload.get("note"), required=False, what="Ghi chú ban hành")
    decision = (
        ApprovalDecision.objects.filter(
            approval_request__version=v, decision=ApprovalDecision.Decision.APPROVED
        )
        .select_related("approval_request")
        .first()
    )
    digest = current_hash(v)
    if (
        decision is None
        or not (digest == v.approved_hash == decision.content_hash)
        or not verify_decision_signature(decision)
    ):
        _deny(ErrorCode.INTEGRITY_MISMATCH, "Nội dung hoặc chữ ký phê duyệt không khớp; không thể ban hành.")
    specs = payload.get("targets") or distribution.default_target_specs(ctx.policy)
    if not specs:
        _deny(ErrorCode.VALIDATION_ERROR, "Chọn ít nhất một đối tượng phân phối.")
    publication, recipients = distribution.create_publication(
        v, ctx.actor, effective_date=effective_date, ack_due_date=ack_due, note=note, specs=specs, now=now
    )
    fields = {"published_at": now, "effective_date": effective_date}
    changes = {
        "effective_date": effective_date.isoformat(),
        "ack_due_date": ack_due.isoformat() if ack_due else None,
        "recipients": len(recipients),
    }
    extra = [("DISTRIBUTION_CREATED", {"publication": publication.pk, "targets": [s["type"] for s in specs]})]
    notify(
        stakeholders(v),
        kind="VERSION_PUBLISHED",
        title=f"{ctx.policy.code} v{v.label} đã được ban hành",
        link_path=_link(v),
        exclude=ctx.actor,
    )
    if effective_date > today:
        return Outcome(S.PUBLISHED, fields=fields, changes=changes, extra_events=extra)
    record_transition(
        version=v, action="publish", from_status=S.APPROVED, to_status=S.PUBLISHED, actor=ctx.actor
    )
    activation_fields, activation_changes = _activation_effects(ctx, effective_date=effective_date, now=now)
    fields.update(activation_fields)
    distribution.notify_new_effective(v, recipients)
    extra.append(("VERSION_EFFECTIVE", activation_changes))
    return Outcome(
        S.EFFECTIVE,
        fields=fields,
        changes=changes,
        extra_events=extra,
        record_action="activate",
        record_from=S.PUBLISHED,
    )


def _t12_activate(ctx: Ctx) -> Outcome:
    v = ctx.version
    now, today = timezone.now(), ctx.payload.get("today") or timezone.localdate()
    if v.effective_date is None or v.effective_date > today:
        _deny(ErrorCode.INVALID_TRANSITION, "Chưa đến ngày hiệu lực.")
    fields, changes = _activation_effects(ctx, effective_date=v.effective_date, now=now)
    distribution.notify_new_effective(v, distribution.pending_recipients(v))
    return Outcome(S.EFFECTIVE, fields=fields, changes=changes)


def run_effective_transitions(today=None) -> list[int]:
    """T12 for every PUBLISHED version whose effective date has come (idempotent: an already
    EFFECTIVE version is no longer selected). Returns the activated version ids."""
    today = today or timezone.localdate()
    system = User.objects.get(username="system")
    activated = []
    due = PolicyVersion.objects.filter(status=S.PUBLISHED, effective_date__lte=today).values_list(
        "pk", flat=True
    )
    for version_id in list(due):
        try:
            perform_transition(
                version_id=version_id, action="activate", actor=system, internal=True, today=today
            )
            activated.append(version_id)
        except BusinessRuleViolation:
            continue  # already handled elsewhere or not due; denial is audited by perform_transition
        except Exception:  # noqa: BLE001 - one broken version must not block the others
            logger.exception("Activation of version %s failed", version_id)
            continue
    return activated


def _close_open_requests(version, now) -> None:
    """Cancel an open review round and a pending approval of a version that is being discarded."""
    for request in ReviewRequest.objects.filter(version=version, status=ReviewStatus.OPEN):
        request.assignments.filter(status=AssignmentStatus.PENDING).update(
            status=AssignmentStatus.CANCELLED, decided_at=now
        )
        ReviewRequest.objects.filter(pk=request.pk).update(status=ReviewStatus.CANCELLED, closed_at=now)
    ApprovalRequest.objects.filter(version=version, status=ApprovalStatus.PENDING).update(
        status=ApprovalStatus.CANCELLED, closed_at=now
    )


def _discard_in_progress(ctx: Ctx, now, reason: str) -> list[int]:
    from apps.policies.models import IN_PROGRESS_STATUSES

    discarded = []
    others = (
        PolicyVersion.objects.select_for_update()
        .filter(policy=ctx.policy, status__in=IN_PROGRESS_STATUSES)
        .exclude(pk=ctx.version.pk)
    )
    for other in others:
        _close_open_requests(other, now)
        before = other.status
        PolicyVersion.objects.filter(pk=other.pk).update(
            status=S.DISCARDED,
            discarded_at=now,
            discarded_by=ctx.actor,
            discard_reason=f"Chính sách bị thu hồi: {reason}"[:4000],
            updated_at=now,
        )
        record_transition(
            version=other,
            action="discard",
            from_status=before,
            to_status=S.DISCARDED,
            actor=ctx.actor,
            comment="Chính sách bị thu hồi",
        )
        record_event(
            category=Category.WORKFLOW,
            action="VERSION_DISCARDED",
            actor=ctx.actor,
            resource_type="policy_version",
            resource_id=other.pk,
            policy_version_id=other.pk,
            before_state=before,
            after_state=S.DISCARDED,
            changes={"transition": "T14", "cause": "policy_withdrawn"},
        )
        discarded.append(other.pk)
    return discarded


def _t14_withdraw(ctx: Ctx) -> Outcome:
    from apps.reviews import services as reviews
    from apps.reviews.models import PolicyWithdrawal

    v, policy, payload = ctx.version, ctx.policy, ctx.payload
    if ctx.actor.pk in author_ids(v):
        _deny(ErrorCode.SOD_VIOLATION, "Người đã soạn phiên bản này không được thu hồi chính sách.")
    reason = _clean_text(payload.get("comment"), required=True, what="Lý do thu hồi")
    number = (payload.get("decision_number") or "").strip()
    if not number or len(number) > 50:
        _deny(ErrorCode.VALIDATION_ERROR, "Số quyết định thu hồi là bắt buộc (tối đa 50 ký tự).")
    decision_date = payload.get("decision_date")
    if not isinstance(decision_date, date) or decision_date > timezone.localdate():
        _deny(ErrorCode.VALIDATION_ERROR, "Ngày quyết định là bắt buộc và không được ở tương lai.")
    if (payload.get("confirm_code") or "").strip() != policy.code:
        _deny(ErrorCode.VALIDATION_ERROR, "Mã chính sách nhập lại không khớp.")
    now = timezone.now()
    recipients = list(User.objects.filter(policy_recipients__version=v).distinct())
    cancelled_recipients = distribution.cancel_pending_recipients(v)
    # An older EFFECTIVE version (when withdrawing a PUBLISHED one) goes down with the policy.
    for older in (
        PolicyVersion.objects.select_for_update().filter(policy=policy, status=S.EFFECTIVE).exclude(pk=v.pk)
    ):
        PolicyVersion.objects.filter(pk=older.pk).update(status=S.WITHDRAWN, withdrawn_at=now, updated_at=now)
        distribution.cancel_pending_recipients(older)
        record_transition(
            version=older,
            action="withdraw",
            from_status=S.EFFECTIVE,
            to_status=S.WITHDRAWN,
            actor=ctx.actor,
            comment=reason,
        )
        recipients += list(User.objects.filter(policy_recipients__version=older).distinct())
    discarded = _discard_in_progress(ctx, now, reason)
    tasks = reviews.cancel_open_tasks(policy, "Chính sách bị thu hồi", ctx.actor)
    Policy.objects.filter(pk=policy.pk).update(
        status="WITHDRAWN", current_version=None, next_review_date=None, updated_at=now
    )
    PolicyWithdrawal.objects.create(
        policy=policy,
        version=v,
        decision_number=number,
        decision_date=decision_date,
        reason=reason,
        withdrawn_by=ctx.actor,
        withdrawn_at=now,
    )
    notify(
        recipients + list(stakeholders(v)),
        kind="POLICY_WITHDRAWN",
        title=f"Chính sách {policy.code} đã bị thu hồi (QĐ {number})",
        body=reason[:500],
        link_path=_link(v),
        exclude=ctx.actor,
    )
    return Outcome(
        S.WITHDRAWN,
        fields={"withdrawn_at": now},
        changes={
            "decision_number": number,
            "decision_date": decision_date.isoformat(),
            "discarded_versions": discarded,
            "cancelled_tasks": [t.pk for t in tasks],
            "cancelled_recipients": cancelled_recipients,
        },
        comment=reason,
    )


def _t15_archive(ctx: Ctx) -> Outcome:
    v, policy = ctx.version, ctx.policy
    now = timezone.now()
    live = (
        PolicyVersion.objects.filter(policy=policy)
        .exclude(pk=v.pk)
        .exclude(status__in=[S.ARCHIVED, S.DISCARDED])
        .exists()
    )
    changes = {}
    if policy.status == "WITHDRAWN" and not live:
        Policy.objects.filter(pk=policy.pk).update(status="ARCHIVED", updated_at=now)
        changes["policy_archived"] = True
    return Outcome(
        S.ARCHIVED,
        fields={"archived_at": now},
        changes=changes,
        comment=(ctx.payload.get("comment") or "").strip()[:MAX_TEXT],
    )


TRANSITIONS: dict[str, TransitionSpec] = {
    spec.action: spec
    for spec in (
        TransitionSpec(
            "T03",
            "submit_review",
            (S.DRAFT, S.REVISION_REQUIRED),
            "workflow.submit_for_review",
            "REVIEW_SUBMITTED",
            "Gửi thẩm định",
            "author",
            _t03_submit_review,
        ),
        TransitionSpec(
            "T04",
            "request_revision",
            (S.PENDING_REVIEW,),
            "workflow.perform_review",
            "REVIEW_CHANGES_REQUESTED",
            "Yêu cầu chỉnh sửa",
            "reviewer",
            _t04_request_revision,
        ),
        TransitionSpec(
            "T05",
            "complete_review",
            (S.PENDING_REVIEW,),
            "workflow.perform_review",
            "REVIEW_COMPLETED",
            "Hoàn tất thẩm định",
            "reviewer",
            _t05_complete_review,
        ),
        TransitionSpec(
            "T06",
            "recall_review",
            (S.PENDING_REVIEW,),
            "workflow.submit_for_review",
            "REVIEW_RECALLED",
            "Thu hồi yêu cầu thẩm định",
            "author",
            _t06_recall_review,
        ),
        TransitionSpec(
            "T06b",
            "reopen_reviewed",
            (S.REVIEWED,),
            "workflow.submit_for_review",
            "VERSION_REOPENED",
            "Mở lại để chỉnh sửa",
            "author",
            _t06b_reopen_reviewed,
        ),
        TransitionSpec(
            "T07",
            "submit_approval",
            (S.REVIEWED,),
            "workflow.submit_for_approval",
            "APPROVAL_SUBMITTED",
            "Gửi phê duyệt",
            "author",
            _t07_submit_approval,
        ),
        TransitionSpec(
            "T08",
            "approve",
            (S.PENDING_APPROVAL,),
            "workflow.approve_version",
            "VERSION_APPROVED",
            "Phê duyệt",
            "approver",
            _t08_approve,
        ),
        TransitionSpec(
            "T09",
            "reject",
            (S.PENDING_APPROVAL,),
            "workflow.approve_version",
            "VERSION_REJECTED",
            "Từ chối",
            "approver",
            _t09_reject,
        ),
        TransitionSpec(
            "T10",
            "reopen",
            (S.REJECTED,),
            "policies.change_policyversion",
            "VERSION_REOPENED",
            "Mở lại thành bản nháp",
            "author",
            _t10_reopen,
        ),
        TransitionSpec(
            "T17",
            "discard",
            (S.DRAFT, S.REVISION_REQUIRED, S.REJECTED),
            "policies.change_policyversion",
            "VERSION_DISCARDED",
            "Hủy bỏ",
            "author",
            _t17_discard,
        ),
        TransitionSpec(
            "T18",
            "cancel_approved",
            (S.APPROVED,),
            "workflow.publish_version",
            "VERSION_DISCARDED",
            "Hủy bản đã phê duyệt",
            "any",
            _t18_cancel_approved,
        ),
        TransitionSpec(
            "T11",
            "publish",
            (S.APPROVED,),
            "workflow.publish_version",
            "VERSION_PUBLISHED",
            "Ban hành",
            "publisher",
            _t11_publish,
        ),
        TransitionSpec(
            "T12",
            "activate",
            (S.PUBLISHED,),
            "workflow.publish_version",
            "VERSION_EFFECTIVE",
            "Kích hoạt hiệu lực",
            "system",
            _t12_activate,
        ),
        TransitionSpec(
            "T14",
            "withdraw",
            (S.EFFECTIVE, S.PUBLISHED),
            "workflow.withdraw_policy",
            "POLICY_WITHDRAWN",
            "Thu hồi chính sách",
            "withdrawer",
            _t14_withdraw,
        ),
        TransitionSpec(
            "T15",
            "archive",
            (S.SUPERSEDED, S.WITHDRAWN),
            "workflow.archive_policy",
            "VERSION_ARCHIVED",
            "Lưu trữ",
            "any",
            _t15_archive,
        ),
    )
}


# ------------------------------------------------------------------ engine


def available_actions(user, version) -> list[TransitionSpec]:
    """Cheap UI hint only; `perform_transition` re-checks everything."""
    result = []
    for spec in TRANSITIONS.values():
        if spec.role == "system" or version.status not in spec.sources or not user.has_perm(spec.permission):
            continue
        if spec.role == "author" and not author_or_owner(user, version):
            continue
        if spec.role == "withdrawer" and user.pk in author_ids(version):
            continue
        if (
            spec.role == "reviewer"
            and not ReviewAssignment.objects.filter(
                review_request__version=version,
                review_request__status=ReviewStatus.OPEN,
                reviewer=user,
                status=AssignmentStatus.PENDING,
            ).exists()
        ):
            continue
        if (
            spec.role == "approver"
            and not ApprovalRequest.objects.filter(
                version=version, status=ApprovalStatus.PENDING, approver=user
            ).exists()
        ):
            continue
        result.append(spec)
    return result


def perform_transition(
    *, version_id: int, action: str, actor, meta=None, internal: bool = False, **payload
) -> PolicyVersion:
    spec = TRANSITIONS.get(action)
    try:
        return _perform(version_id, action, spec, actor, payload, meta, internal)
    except BusinessRuleViolation as error:
        event = spec.event if spec else "TRANSITION_DENIED"
        record_denied(
            category=Category.WORKFLOW,
            action=event,
            actor=actor,
            error=error,
            meta=meta,
            resource_type="policy_version",
            resource_id=version_id,
            policy_version_id=version_id,
        )
        if error.code == ErrorCode.INTEGRITY_MISMATCH:
            record_event(
                category=Category.INTEGRITY,
                action="INTEGRITY_MISMATCH",
                result=Result.FAILURE,
                actor=actor,
                resource_type="policy_version",
                resource_id=version_id,
                policy_version_id=version_id,
                changes={"during": action},
                failure_reason="CONTENT_HASH_MISMATCH",
                request_meta=meta,
            )
        raise
    except Exception:
        # NFR-REL.02: the transaction has rolled back; leave a trace of the failed attempt.
        try:
            event = spec.event if spec else "TRANSITION_DENIED"
            record_event(
                category=Category.WORKFLOW,
                action=event,
                result=Result.FAILURE,
                actor=actor,
                resource_type="policy_version",
                resource_id=version_id,
                policy_version_id=version_id,
                failure_reason="INTERNAL_ERROR",
                request_meta=meta,
            )
        except Exception:  # noqa: BLE001 - never mask the original error
            logger.exception("Could not audit internal error during %s", action)
        raise


def _perform(version_id, action, spec, actor, payload, meta, internal=False) -> PolicyVersion:
    if spec is None:
        _deny(ErrorCode.INVALID_TRANSITION, "Hành động không tồn tại.")
    with transaction.atomic():
        policy_id = PolicyVersion.objects.values_list("policy_id", flat=True).get(pk=version_id)
        policy = Policy.objects.select_for_update().get(pk=policy_id)  # lock order: Policy, then Version
        version = (
            PolicyVersion.objects.select_for_update()
            .select_related("policy", "created_by")
            .get(pk=version_id)
        )
        if version.status not in spec.sources:
            _deny(
                ErrorCode.INVALID_TRANSITION,
                f"Không thể thực hiện '{spec.label}' khi phiên bản đang ở trạng thái "
                f"{version.get_status_display()}.",
            )
        system_call = internal and spec.role == "system" and getattr(actor, "is_system", False)
        if not system_call and (
            spec.role == "system"
            or actor is None
            or not actor.is_authenticated
            or not actor.has_perm(spec.permission)
        ):
            _deny(ErrorCode.PERMISSION_DENIED, "Bạn không có quyền thực hiện thao tác này.")
        from_status = version.status
        outcome = spec.handler(Ctx(actor, policy, version, payload, spec))
        PolicyVersion.objects.filter(pk=version.pk).update(
            status=outcome.to_status, updated_at=timezone.now(), **outcome.fields
        )
        version.refresh_from_db()
        record_transition(
            version=version,
            action=outcome.record_action or spec.action,
            from_status=outcome.record_from or from_status,
            to_status=outcome.to_status,
            actor=actor,
            comment=outcome.comment,
        )
        record_event(
            category=Category.WORKFLOW,
            action=spec.event,
            actor=actor,
            resource_type="policy_version",
            resource_id=version.pk,
            policy_version_id=version.pk,
            before_state=from_status,
            after_state=outcome.to_status,
            changes={"transition": spec.id, **outcome.changes},
            request_meta=meta,
        )
        for extra_action, extra_changes in outcome.extra_events:
            record_event(
                category=Category.WORKFLOW,
                action=extra_action,
                actor=actor,
                resource_type="policy_version",
                resource_id=version.pk,
                policy_version_id=version.pk,
                changes=extra_changes,
                request_meta=meta,
            )
    return version
