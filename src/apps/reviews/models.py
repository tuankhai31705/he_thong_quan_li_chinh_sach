"""Periodic review tasks, their results and policy withdrawals (Module 06, DATABASE_DESIGN §3.10)."""

from django.db import models
from django.db.models import Q
from django.utils import timezone


class TaskStatus(models.TextChoices):
    OPEN = "OPEN", "Đang mở"
    COMPLETED = "COMPLETED", "Đã hoàn thành"
    CANCELLED = "CANCELLED", "Đã hủy"


class Outcome(models.TextChoices):
    NO_CHANGE = "NO_CHANGE", "Giữ nguyên"
    UPDATE_REQUIRED = "UPDATE_REQUIRED", "Cần cập nhật"
    WITHDRAW_RECOMMENDED = "WITHDRAW_RECOMMENDED", "Đề nghị thu hồi"


class PolicyReviewTask(models.Model):
    policy = models.ForeignKey("policies.Policy", on_delete=models.PROTECT, related_name="review_tasks")
    version = models.ForeignKey("policies.PolicyVersion", on_delete=models.PROTECT, related_name="+")
    assigned_to = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="review_tasks")
    assigned_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    due_date = models.DateField()
    status = models.CharField(max_length=12, choices=TaskStatus.choices, default=TaskStatus.OPEN)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=500, blank=True)

    class Meta:
        default_permissions = ("add",)
        permissions = [("view_review_schedule", "Xem lịch rà soát định kỳ")]
        ordering = ["due_date", "id"]
        indexes = [
            models.Index(fields=["assigned_to", "status"], name="ix_reviewtask_assignee_status"),
            models.Index(fields=["due_date"], name="ix_reviewtask_due"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["policy"], condition=Q(status="OPEN"), name="uq_one_open_review_task_per_policy"
            ),
            models.CheckConstraint(condition=Q(status__in=TaskStatus.values), name="reviewtask_status_valid"),
            models.CheckConstraint(
                condition=Q(status="OPEN") | Q(closed_at__isnull=False), name="reviewtask_closed_has_time"
            ),
        ]

    def __str__(self) -> str:
        return f"review task {self.pk} ({self.status})"


class PolicyReviewResult(models.Model):
    """Append-only (trigger)."""

    task = models.OneToOneField(PolicyReviewTask, on_delete=models.PROTECT, related_name="result")
    outcome = models.CharField(max_length=24, choices=Outcome.choices)
    comments = models.TextField()
    reviewed_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    reviewed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        default_permissions = ()
        constraints = [
            models.CheckConstraint(
                condition=Q(outcome__in=Outcome.values), name="reviewresult_outcome_valid"
            ),
            models.CheckConstraint(condition=~Q(comments=""), name="reviewresult_comments_required"),
        ]

    def __str__(self) -> str:
        return f"review result {self.pk} ({self.outcome})"


class PolicyWithdrawal(models.Model):
    """The record of a withdrawal decision (BR-06.03/04). Append-only (trigger)."""

    policy = models.ForeignKey("policies.Policy", on_delete=models.PROTECT, related_name="withdrawals")
    version = models.OneToOneField(
        "policies.PolicyVersion", on_delete=models.PROTECT, related_name="withdrawal"
    )
    decision_number = models.CharField(max_length=50)
    decision_date = models.DateField()
    reason = models.TextField()
    withdrawn_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    withdrawn_at = models.DateTimeField(default=timezone.now)

    class Meta:
        default_permissions = ()
        ordering = ["-withdrawn_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=~Q(decision_number=""), name="withdrawal_number_required"),
            models.CheckConstraint(condition=~Q(reason=""), name="withdrawal_reason_required"),
        ]

    def __str__(self) -> str:
        return f"withdrawal {self.decision_number}"
