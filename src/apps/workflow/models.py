"""Workflow records (DATABASE_DESIGN §3.8). History, comments and decisions are append-only
(DB triggers in migration 0002)."""

from django.db import models
from django.db.models import Q
from django.db.models.functions import Length
from django.db.models.lookups import LessThanOrEqual

HEX64 = r"^[0-9a-f]{64}$"


class ReviewStatus(models.TextChoices):
    OPEN = "OPEN", "Đang thẩm định"
    CHANGES_REQUESTED = "CHANGES_REQUESTED", "Yêu cầu chỉnh sửa"
    COMPLETED = "COMPLETED", "Hoàn tất"
    CANCELLED = "CANCELLED", "Đã hủy"


class AssignmentStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ thẩm định"
    COMPLETED = "COMPLETED", "Đã hoàn tất"
    CHANGES_REQUESTED = "CHANGES_REQUESTED", "Yêu cầu chỉnh sửa"
    CANCELLED = "CANCELLED", "Đã hủy"


class ApprovalStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ phê duyệt"
    APPROVED = "APPROVED", "Đã phê duyệt"
    REJECTED = "REJECTED", "Bị từ chối"
    CANCELLED = "CANCELLED", "Đã hủy"


class WorkflowTransition(models.Model):
    """Append-only history of every state change (and creation) of a version."""

    policy = models.ForeignKey("policies.Policy", on_delete=models.PROTECT, related_name="transitions")
    version = models.ForeignKey(
        "policies.PolicyVersion", on_delete=models.PROTECT, related_name="transitions"
    )
    action = models.CharField(max_length=40)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    actor = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    comment = models.TextField(blank=True)
    request_id = models.UUIDField(null=True, blank=True)
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["occurred_at", "id"]
        default_permissions = ()
        permissions = [
            ("submit_for_review", "Gửi chính sách đi thẩm định"),
            ("perform_review", "Thẩm định chính sách được giao"),
            ("submit_for_approval", "Gửi chính sách đi phê duyệt"),
            ("approve_version", "Phê duyệt hoặc từ chối chính sách được giao"),
            ("publish_version", "Ban hành chính sách đã phê duyệt"),
            ("withdraw_policy", "Thu hồi chính sách"),
            ("archive_policy", "Lưu trữ chính sách"),
        ]
        indexes = [models.Index(fields=["version", "occurred_at"], name="ix_transition_version_time")]

    def __str__(self) -> str:
        return f"{self.version_id}: {self.from_status}->{self.to_status} ({self.action})"


class ReviewRequest(models.Model):
    version = models.ForeignKey(
        "policies.PolicyVersion", on_delete=models.PROTECT, related_name="review_requests"
    )
    round = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.OPEN)
    submitted_hash = models.CharField(max_length=64)
    requested_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["round"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["version", "round"], name="uq_review_version_round"),
            models.UniqueConstraint(
                fields=["version"], condition=Q(status="OPEN"), name="uq_one_open_review_per_version"
            ),
            models.CheckConstraint(condition=Q(status__in=ReviewStatus.values), name="review_status_valid"),
            models.CheckConstraint(condition=Q(submitted_hash__regex=HEX64), name="review_hash_hex"),
        ]

    def __str__(self) -> str:
        return f"review {self.version_id}#{self.round}"


class ReviewAssignment(models.Model):
    review_request = models.ForeignKey(ReviewRequest, on_delete=models.PROTECT, related_name="assignments")
    reviewer = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="review_assignments")
    status = models.CharField(
        max_length=20, choices=AssignmentStatus.choices, default=AssignmentStatus.PENDING
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(
                fields=["review_request", "reviewer"], name="uq_assignment_request_reviewer"
            ),
            models.CheckConstraint(
                condition=Q(status__in=AssignmentStatus.values), name="assignment_status_valid"
            ),
        ]
        indexes = [models.Index(fields=["reviewer", "status"], name="ix_assignment_reviewer_status")]

    def __str__(self) -> str:
        return f"{self.reviewer_id}@{self.review_request_id}"


class ReviewComment(models.Model):
    class Kind(models.TextChoices):
        COMMENT = "COMMENT", "Nhận xét"
        CHANGE_REQUEST = "CHANGE_REQUEST", "Yêu cầu chỉnh sửa"
        COMPLETION = "COMPLETION", "Hoàn tất thẩm định"

    review_request = models.ForeignKey(ReviewRequest, on_delete=models.PROTECT, related_name="comments")
    assignment = models.ForeignKey(
        ReviewAssignment, null=True, blank=True, on_delete=models.PROTECT, related_name="comments"
    )
    author = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    section_ref = models.CharField(max_length=100, blank=True)
    body = models.TextField()
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.COMMENT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        default_permissions = ()
        constraints = [
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("body"), 4000), name="review_comment_len"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=["COMMENT", "CHANGE_REQUEST", "COMPLETION"]),
                name="review_comment_kind_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind} by {self.author_id}"


class ApprovalRequest(models.Model):
    version = models.ForeignKey(
        "policies.PolicyVersion", on_delete=models.PROTECT, related_name="approval_requests"
    )
    approver = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="approval_requests")
    requested_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    requested_hash = models.CharField(max_length=64)
    status = models.CharField(max_length=20, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(
                fields=["version"], condition=Q(status="PENDING"), name="uq_one_pending_approval_per_version"
            ),
            models.CheckConstraint(
                condition=Q(status__in=ApprovalStatus.values), name="approval_status_valid"
            ),
            models.CheckConstraint(condition=Q(requested_hash__regex=HEX64), name="approval_hash_hex"),
        ]
        indexes = [models.Index(fields=["approver", "status"], name="ix_approval_approver_status")]

    def __str__(self) -> str:
        return f"approval {self.version_id} -> {self.approver_id}"


class ApprovalDecision(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Phê duyệt"
        REJECTED = "REJECTED", "Từ chối"

    approval_request = models.OneToOneField(
        ApprovalRequest, on_delete=models.PROTECT, related_name="decision"
    )
    decision = models.CharField(max_length=10, choices=Decision.choices)
    content_hash = models.CharField(max_length=64)
    comment = models.TextField(blank=True)
    decided_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    decided_at = models.DateTimeField()
    signature = models.CharField(max_length=64)

    class Meta:
        default_permissions = ()
        constraints = [
            models.CheckConstraint(condition=Q(decision__in=["APPROVED", "REJECTED"]), name="decision_valid"),
            models.CheckConstraint(
                condition=~Q(decision="REJECTED") | ~Q(comment=""), name="decision_reject_needs_reason"
            ),
            models.CheckConstraint(condition=Q(content_hash__regex=HEX64), name="decision_hash_hex"),
            models.CheckConstraint(condition=Q(signature__regex=HEX64), name="decision_signature_hex"),
        ]

    def __str__(self) -> str:
        return f"{self.decision} by {self.decided_by_id}"
