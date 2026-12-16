"""Periodic review (FR-06.01..09): tasks, results, reminders. Withdrawal (T14) lives in the
Workflow Engine; this module provides the helpers it calls."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import Category
from apps.audit.services import record_event
from apps.core.audit_helpers import denied_on_violation
from apps.core.dates import add_months
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import require_perm
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.policies import selectors as policy_selectors
from apps.policies.models import Policy, PolicyStatus

from .models import Outcome, PolicyReviewResult, PolicyReviewTask, TaskStatus


def _deny(code, message):
    raise BusinessRuleViolation(code, message)


def task_link(task) -> str:
    return f"/reviews/tasks/{task.pk}/"


def can_be_assignee(user) -> bool:
    """FR-06.06: the assignee must be able to author (AUT) or review (REV), checked by permission."""
    return user.is_active and (
        user.has_perm("policies.change_policyversion") or user.has_perm("workflow.perform_review")
    )


@denied_on_violation("REVIEW_TASK_ASSIGNED", "policy", Category.REVIEW)
def assign_review_task(actor, policy, assignee, due_date, note: str = "", *, meta=None) -> PolicyReviewTask:
    require_perm(actor, "reviews.add_policyreviewtask")
    note = (note or "").strip()
    if len(note) > 500:
        _deny(ErrorCode.VALIDATION_ERROR, "Ghi chú tối đa 500 ký tự.")
    with transaction.atomic():
        locked = Policy.objects.select_for_update(of=("self",)).get(pk=policy.pk)
        if actor.pk != locked.owner_id and not actor.has_perm("policies.manage_any_policy"):
            _deny(
                ErrorCode.PERMISSION_DENIED, "Chỉ người phụ trách hoặc người phê duyệt mới giao được rà soát."
            )
        if locked.status != PolicyStatus.ACTIVE or locked.current_version_id is None:
            _deny(ErrorCode.INVALID_TRANSITION, "Chỉ giao rà soát cho chính sách đang hiệu lực.")
        if assignee is None or not can_be_assignee(assignee):
            _deny(ErrorCode.VALIDATION_ERROR, "Người được giao phải là tác giả hoặc người thẩm định.")
        if due_date is None:
            _deny(ErrorCode.VALIDATION_ERROR, "Hạn hoàn thành là bắt buộc.")
        if locked.review_tasks.filter(status=TaskStatus.OPEN).exists():
            _deny(ErrorCode.CONFLICT, "Chính sách đã có nhiệm vụ rà soát đang mở.")
        try:
            with transaction.atomic():
                task = PolicyReviewTask.objects.create(
                    policy=locked,
                    version_id=locked.current_version_id,
                    assigned_to=assignee,
                    assigned_by=actor,
                    due_date=due_date,
                    note=note,
                )
        except IntegrityError as exc:
            raise BusinessRuleViolation(ErrorCode.CONFLICT, "Chính sách vừa được giao rà soát.") from exc
        record_event(
            category=Category.REVIEW,
            action="REVIEW_TASK_ASSIGNED",
            actor=actor,
            resource_type="review_task",
            resource_id=task.pk,
            policy_version_id=task.version_id,
            changes={"policy": locked.code, "assignee": assignee.pk, "due_date": due_date.isoformat()},
            request_meta=meta,
        )
        notify(
            [assignee],
            kind="REVIEW_TASK_ASSIGNED",
            title=f"Được giao rà soát chính sách {locked.code}",
            body=f"Hạn hoàn thành: {due_date:%d/%m/%Y}.",
            link_path=task_link(task),
            exclude=actor,
        )
    return task


@denied_on_violation("PERIODIC_REVIEW_COMPLETED", "review_task", Category.REVIEW)
def record_result(actor, task, outcome: str, comments: str, *, meta=None) -> PolicyReviewResult:
    """FR-06.07/08. Only the assignee records the result."""
    if actor is None or not actor.is_authenticated:
        _deny(ErrorCode.PERMISSION_DENIED, "Bạn không có quyền thực hiện thao tác này.")
    comments = (comments or "").strip()
    with transaction.atomic():
        policy = Policy.objects.select_for_update(of=("self",)).get(pk=task.policy_id)
        locked = PolicyReviewTask.objects.select_for_update().get(pk=task.pk)
        if locked.assigned_to_id != actor.pk:
            _deny(ErrorCode.PERMISSION_DENIED, "Chỉ người được giao mới ghi nhận được kết quả rà soát.")
        if locked.status != TaskStatus.OPEN:
            _deny(ErrorCode.ALREADY_PROCESSED, "Nhiệm vụ rà soát đã được xử lý hoặc hủy.")
        if outcome not in Outcome.values:
            _deny(ErrorCode.VALIDATION_ERROR, "Kết quả rà soát không hợp lệ.")
        if not comments:
            _deny(ErrorCode.VALIDATION_ERROR, "Nhận xét là bắt buộc.")
        if len(comments) > 4000:
            _deny(ErrorCode.VALIDATION_ERROR, "Nhận xét tối đa 4000 ký tự.")
        if policy.status != PolicyStatus.ACTIVE:
            _deny(ErrorCode.INVALID_TRANSITION, "Chính sách không còn hiệu lực.")
        now = timezone.now()
        result = PolicyReviewResult.objects.create(
            task=locked, outcome=outcome, comments=comments, reviewed_by=actor, reviewed_at=now
        )
        locked.status = TaskStatus.COMPLETED
        locked.closed_at = now
        locked.save(update_fields=["status", "closed_at"])
        changes = {"outcome": outcome, "task": locked.pk}
        fields = {"last_reviewed_at": now, "updated_at": now}
        if outcome == Outcome.NO_CHANGE:
            next_review = add_months(timezone.localdate(), policy.review_cycle_months)
            fields["next_review_date"] = next_review
            changes["next_review_date"] = next_review.isoformat()
        Policy.objects.filter(pk=policy.pk).update(**fields)
        record_event(
            category=Category.REVIEW,
            action="PERIODIC_REVIEW_COMPLETED",
            actor=actor,
            resource_type="review_task",
            resource_id=locked.pk,
            policy_version_id=locked.version_id,
            changes=changes,
            request_meta=meta,
        )
        title = f"{policy.code}: rà soát định kỳ – {Outcome(outcome).label}"
        notify(
            [policy.owner, locked.assigned_by],
            kind="REVIEW_RESULT",
            title=title,
            body=comments[:500],
            link_path=task_link(locked),
            exclude=actor,
        )
        if outcome == Outcome.WITHDRAW_RECOMMENDED:
            notify(
                policy_selectors.users_with_perm("workflow", "withdraw_policy"),
                kind="WITHDRAW_RECOMMENDED",
                title=f"Đề nghị thu hồi chính sách {policy.code}",
                body=comments[:500],
                link_path=task_link(locked),
                exclude=actor,
            )
    return result


@denied_on_violation("REVIEW_TASK_CANCELLED", "review_task", Category.REVIEW)
def cancel_task(actor, task, reason: str, *, meta=None) -> PolicyReviewTask:
    reason = (reason or "").strip()
    if not reason:
        _deny(ErrorCode.VALIDATION_ERROR, "Lý do hủy là bắt buộc.")
    with transaction.atomic():
        locked = PolicyReviewTask.objects.select_for_update().select_related("policy").get(pk=task.pk)
        if actor.pk not in (locked.assigned_by_id, locked.policy.owner_id) and not actor.has_perm(
            "policies.manage_any_policy"
        ):
            _deny(ErrorCode.PERMISSION_DENIED, "Chỉ người giao hoặc người phụ trách mới hủy được nhiệm vụ.")
        if locked.status != TaskStatus.OPEN:
            _deny(ErrorCode.ALREADY_PROCESSED, "Nhiệm vụ đã được xử lý hoặc hủy.")
        _close_cancelled(locked, reason[:500], actor, meta)
        notify(
            [locked.assigned_to],
            kind="REVIEW_TASK_CANCELLED",
            title=f"Nhiệm vụ rà soát {locked.policy.code} đã bị hủy",
            body=reason[:500],
            link_path=task_link(locked),
            exclude=actor,
        )
    return locked


def _close_cancelled(task, reason: str, actor, meta) -> None:
    PolicyReviewTask.objects.filter(pk=task.pk).update(
        status=TaskStatus.CANCELLED, closed_at=timezone.now(), cancel_reason=reason
    )
    record_event(
        category=Category.REVIEW,
        action="REVIEW_TASK_CANCELLED",
        actor=actor,
        resource_type="review_task",
        resource_id=task.pk,
        policy_version_id=task.version_id,
        changes={"reason": reason},
        request_meta=meta,
    )


def cancel_open_tasks(policy, reason: str, actor, meta=None) -> list[PolicyReviewTask]:
    """Used by T14 inside the engine transaction."""
    tasks = list(PolicyReviewTask.objects.select_for_update().filter(policy=policy, status=TaskStatus.OPEN))
    for task in tasks:
        _close_cancelled(task, reason[:500], actor, meta)
    return tasks


# ------------------------------------------------------------------ schedule (FR-06.03/04)


def warning_days() -> int:
    return settings.REVIEW_WARNING_DAYS


def _scheduled(user):
    return policy_selectors.visible_policies(user).filter(
        status=PolicyStatus.ACTIVE, next_review_date__isnull=False
    )


def due_soon(user, today=None):
    today = today or timezone.localdate()
    return (
        _scheduled(user)
        .filter(next_review_date__gte=today, next_review_date__lte=today + timedelta(days=warning_days()))
        .select_related("owner", "current_version")
        .order_by("next_review_date", "code")
    )


def overdue(user, today=None):
    today = today or timezone.localdate()
    return (
        _scheduled(user)
        .filter(next_review_date__lt=today)
        .select_related("owner", "current_version")
        .order_by("next_review_date", "code")
    )


def my_tasks(user):
    return (
        PolicyReviewTask.objects.filter(assigned_to=user)
        .select_related("policy", "assigned_by")
        .order_by("status", "due_date")
    )


def task_visible_to(user, task) -> bool:
    return (
        user.pk in (task.assigned_to_id, task.assigned_by_id, task.policy.owner_id)
        or user.has_perm("policies.view_all_policies")
        or user.has_perm("policies.manage_any_policy")
    )


# ------------------------------------------------------------------ reminders (FR-06.05)


def run_review_reminders(today=None) -> int:
    """One notification per (policy, recipient) per day for policies due within the warning window
    or overdue. Recipients: owner and the assignee of an open task. Idempotent within a day."""
    from django.contrib.auth import get_user_model

    today = today or timezone.localdate()
    system = get_user_model().objects.get(username="system")
    due = Policy.objects.filter(
        status=PolicyStatus.ACTIVE,
        next_review_date__isnull=False,
        next_review_date__lte=today + timedelta(days=warning_days()),
    ).select_related("owner")
    sent = 0
    for policy in due:
        recipients = [policy.owner]
        recipients += [t.assigned_to for t in policy.review_tasks.filter(status=TaskStatus.OPEN)]
        link = f"/policies/{policy.pk}/"
        late = policy.next_review_date < today
        already = set(
            Notification.objects.filter(
                kind="REVIEW_DUE", link_path=link, created_at__date=today
            ).values_list("recipient_id", flat=True)
        )
        todo = [u for u in recipients if u.pk not in already]
        before = Notification.objects.count()
        state = "quá hạn" if late else "sắp đến hạn"
        notify(
            todo,
            kind="REVIEW_DUE",
            title=f"{policy.code}: {state} rà soát ({policy.next_review_date:%d/%m/%Y})",
            link_path=link,
        )
        sent += Notification.objects.count() - before
    if sent:
        record_event(
            category=Category.REVIEW,
            action="REVIEW_REMINDERS_SENT",
            actor=system,
            changes={"notifications": sent},
        )
    return sent
