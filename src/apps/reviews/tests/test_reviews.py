"""Module 06: periodic review, tasks, results, reminders (TC-RV-01..08, 13)."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import DatabaseError, transaction
from django.test import Client
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.dates import add_months
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.notifications.models import Notification
from apps.policies import services as policy_services
from apps.policies.models import Policy, PolicyVersion
from apps.reviews import services
from apps.reviews.models import PolicyReviewResult, PolicyReviewTask
from apps.workflow import engine

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _code(call, *args, **kwargs):
    with pytest.raises(BusinessRuleViolation) as exc:
        call(*args, **kwargs)
    return exc.value.code


def _policy(effective):
    return Policy.objects.get(pk=effective.policy_id)


def _assign(effective, owner, assignee, days=7):
    return services.assign_review_task(
        owner, _policy(effective), assignee, timezone.localdate() + timedelta(days=days)
    )


@pytest.mark.tc("TC-RV-01")
def test_next_review_date_is_end_of_month_aware(make_policy, author1, rev1, approver1, approve):
    version = approve(make_policy(review_cycle_months=3))
    day = date(2027, 1, 31)
    engine.perform_transition(
        version_id=version.pk,
        action="publish",
        actor=approver1,
        effective_date=day,
        targets=[{"type": "ALL"}],
    )
    assert engine.run_effective_transitions(today=day) == [version.pk]
    assert _policy(version).next_review_date == date(2027, 4, 30)


@pytest.mark.tc("TC-RV-02")
@pytest.mark.tc("TC-RV-03")
def test_due_soon_and_overdue_boundaries(effective, author1):
    today = timezone.localdate()
    p = _policy(effective)
    for delta, expected in ((30, "soon"), (31, None), (0, "soon"), (-1, "over")):
        Policy.objects.filter(pk=p.pk).update(next_review_date=today + timedelta(days=delta))
        soon = [x.pk for x in services.due_soon(author1, today)]
        over = [x.pk for x in services.overdue(author1, today)]
        assert (p.pk in soon) == (expected == "soon"), delta
        assert (p.pk in over) == (expected == "over"), delta


@pytest.mark.tc("TC-RV-04")
def test_reminders_once_per_policy_per_day(effective, author1, rev1):
    Policy.objects.filter(pk=effective.policy_id).update(
        next_review_date=timezone.localdate() + timedelta(days=5)
    )
    _assign(effective, author1, rev1)
    assert services.run_review_reminders() == 2  # owner + assignee
    assert services.run_review_reminders() == 0
    assert Notification.objects.filter(kind="REVIEW_DUE", recipient=author1).count() == 1
    assert AuditLog.objects.filter(action="REVIEW_REMINDERS_SENT").count() == 1


def test_reminders_skip_far_future_and_inactive(effective):
    assert services.run_review_reminders() == 0  # next review is 12 months away


@pytest.mark.tc("TC-RV-05")
def test_assign_rules(effective, author1, rev1, hr_emp, author2, approver1):
    policy = _policy(effective)
    due = timezone.localdate() + timedelta(days=7)
    assert _code(services.assign_review_task, author1, policy, hr_emp, due) == ErrorCode.VALIDATION_ERROR
    task = services.assign_review_task(author1, policy, rev1, due, "Rà soát năm")
    assert task.status == "OPEN" and task.version_id == effective.pk
    assert _code(services.assign_review_task, author1, policy, rev1, due) == ErrorCode.CONFLICT
    assert Notification.objects.filter(kind="REVIEW_TASK_ASSIGNED", recipient=rev1).count() == 1
    assert AuditLog.objects.filter(action="REVIEW_TASK_ASSIGNED", result="SUCCESS").count() == 1


def test_assign_requires_owner_or_manager_and_active_policy(
    effective, author1, author2, rev1, approver1, hr_emp, make_policy
):
    policy = _policy(effective)
    due = timezone.localdate() + timedelta(days=7)
    assert _code(services.assign_review_task, author2, policy, rev1, due) == ErrorCode.PERMISSION_DENIED
    assert _code(services.assign_review_task, hr_emp, policy, rev1, due) == ErrorCode.PERMISSION_DENIED
    assert services.assign_review_task(approver1, policy, rev1, due).assigned_by_id == approver1.pk
    draft_policy = make_policy(code="POL-555").policy
    assert (
        _code(services.assign_review_task, author1, draft_policy, rev1, due) == ErrorCode.INVALID_TRANSITION
    )


@pytest.mark.tc("TC-RV-06")
def test_no_change_moves_next_review_date(effective, author1, rev1):
    task = _assign(effective, author1, rev1)
    result = services.record_result(rev1, task, "NO_CHANGE", "Vẫn phù hợp")
    task.refresh_from_db()
    assert task.status == "COMPLETED" and result.outcome == "NO_CHANGE"
    p = _policy(effective)
    assert p.next_review_date == add_months(timezone.localdate(), p.review_cycle_months)
    assert p.last_reviewed_at is not None
    assert AuditLog.objects.filter(action="PERIODIC_REVIEW_COMPLETED").exists()
    assert _code(services.record_result, rev1, task, "NO_CHANGE", "lần hai") == ErrorCode.ALREADY_PROCESSED


def test_result_rules(effective, author1, rev1, author2):
    task = _assign(effective, author1, rev1)
    assert _code(services.record_result, author1, task, "NO_CHANGE", "x") == ErrorCode.PERMISSION_DENIED
    assert _code(services.record_result, rev1, task, "NO_CHANGE", "  ") == ErrorCode.VALIDATION_ERROR
    assert _code(services.record_result, rev1, task, "BOGUS", "x") == ErrorCode.VALIDATION_ERROR
    assert PolicyReviewResult.objects.count() == 0
    assert AuditLog.objects.filter(action="PERIODIC_REVIEW_COMPLETED", result="DENIED").count() == 3


def test_result_is_append_only(effective, author1, rev1):
    task = _assign(effective, author1, rev1)
    result = services.record_result(rev1, task, "NO_CHANGE", "ok")
    with pytest.raises(DatabaseError), transaction.atomic():
        PolicyReviewResult.objects.filter(pk=result.pk).update(comments="đổi")
    with pytest.raises(DatabaseError), transaction.atomic():
        PolicyReviewTask.objects.filter(pk=task.pk).delete()


@pytest.mark.tc("TC-RV-07")
def test_update_required_creates_linked_version_that_needs_full_workflow(effective, author1, rev1, approver1):
    task = _assign(effective, author1, rev1)
    before = _policy(effective).next_review_date
    result = services.record_result(rev1, task, "UPDATE_REQUIRED", "Cần cập nhật điều 3")
    assert _policy(effective).next_review_date == before  # not moved
    version = policy_services.create_new_version(
        author1, _policy(effective), "MINOR", "Theo rà soát", review_result=result
    )
    assert version.review_result_id == result.pk and version.status == "DRAFT"
    # cannot publish straight from DRAFT: the full review/approval chain is still required
    with pytest.raises(BusinessRuleViolation):
        engine.perform_transition(
            version_id=version.pk,
            action="publish",
            actor=approver1,
            effective_date=timezone.localdate(),
            targets=[{"type": "ALL"}],
        )
    # the same result cannot seed a second version
    assert (
        _code(
            policy_services.create_new_version,
            author1,
            _policy(effective),
            "MINOR",
            "lại",
            review_result=result,
        )
        is not None
    )


def test_review_result_must_belong_to_policy_and_be_update_required(effective, author1, rev1):
    task = _assign(effective, author1, rev1)
    result = services.record_result(rev1, task, "NO_CHANGE", "ok")
    code = _code(
        policy_services.create_new_version, author1, _policy(effective), "MINOR", "x", review_result=result
    )
    assert code == ErrorCode.VALIDATION_ERROR


@pytest.mark.tc("TC-RV-08")
def test_updated_version_supersedes_and_recomputes_review_date(effective, author1, rev1, approver1, approve):
    task = _assign(effective, author1, rev1)
    result = services.record_result(rev1, task, "UPDATE_REQUIRED", "Cần cập nhật")
    new = policy_services.create_new_version(
        author1, _policy(effective), "MINOR", "Theo rà soát", review_result=result
    )
    approve(new)
    engine.perform_transition(
        version_id=new.pk,
        action="publish",
        actor=approver1,
        effective_date=timezone.localdate(),
        targets=[{"type": "ALL"}],
    )
    old = PolicyVersion.objects.get(pk=effective.pk)
    assert old.status == "SUPERSEDED" and PolicyVersion.objects.get(pk=new.pk).status == "EFFECTIVE"
    p = _policy(effective)
    assert p.next_review_date == add_months(timezone.localdate(), p.review_cycle_months)


@pytest.mark.tc("TC-RV-13")
def test_effective_day_uses_vietnam_time(approved, approver1, monkeypatch):
    day = date(2026, 12, 17)
    # make the (future) publication legal: publish "yesterday" in the fake clock
    fake = datetime(2026, 12, 16, 3, 0, tzinfo=ZoneInfo("UTC"))
    monkeypatch.setattr(timezone, "now", lambda: fake)
    engine.perform_transition(
        version_id=approved.pk,
        action="publish",
        actor=approver1,
        effective_date=day,
        targets=[{"type": "ALL"}],
    )
    assert PolicyVersion.objects.get(pk=approved.pk).status == "PUBLISHED"
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 12, 16, 16, 59, tzinfo=ZoneInfo("UTC")))
    assert engine.run_effective_transitions() == []  # 23:59 in Vietnam on the 16th
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 12, 16, 17, 30, tzinfo=ZoneInfo("UTC")))
    assert engine.run_effective_transitions() == [approved.pk]  # 00:30 on the 17th in Vietnam


def test_cancel_task(effective, author1, rev1, author2):
    task = _assign(effective, author1, rev1)
    assert _code(services.cancel_task, author2, task, "x") == ErrorCode.PERMISSION_DENIED
    assert _code(services.cancel_task, author1, task, " ") == ErrorCode.VALIDATION_ERROR
    services.cancel_task(author1, task, "Không cần nữa")
    task.refresh_from_db()
    assert task.status == "CANCELLED" and task.cancel_reason
    assert _code(services.cancel_task, author1, task, "lại") == ErrorCode.ALREADY_PROCESSED
    assert _assign(effective, author1, rev1).status == "OPEN"  # a new one can be assigned


def test_withdraw_recommended_notifies_withdrawers(effective, author1, rev1, approver1):
    task = _assign(effective, author1, rev1)
    services.record_result(rev1, task, "WITHDRAW_RECOMMENDED", "Không còn áp dụng")
    assert Notification.objects.filter(kind="WITHDRAW_RECOMMENDED", recipient=approver1).exists()
    assert _policy(effective).status == "ACTIVE"  # recommendation only; withdrawal goes through T14


def test_http_flow(effective, author1, rev1, hr_emp, author2):
    due = (timezone.localdate() + timedelta(days=5)).isoformat()
    url = f"/policies/{effective.policy_id}/assign-review/"
    assert _client(author1).get(url).status_code == 200
    r = _client(author1).post(url, {"assignee": rev1.pk, "due_date": due, "note": "n"})
    task = PolicyReviewTask.objects.get()
    assert r.status_code == 302 and r.url == f"/reviews/tasks/{task.pk}/"
    assert (
        _client(author1).post(url, {"assignee": rev1.pk, "due_date": due}).status_code == 200
    )  # CONFLICT shown
    assert _client(hr_emp).post(url, {"assignee": rev1.pk, "due_date": due}).status_code == 403
    page = _client(rev1).get(f"/reviews/tasks/{task.pk}/")
    assert page.status_code == 200 and "Ghi nhận kết quả" in page.content.decode()
    assert _client(hr_emp).get(f"/reviews/tasks/{task.pk}/").status_code == 403  # lacks view_review_schedule
    # author2 has the permission but is not involved: 404 + ACCESS_DENIED audit
    assert _client(author2).get(f"/reviews/tasks/{task.pk}/").status_code == 404
    assert AuditLog.objects.filter(action="ACCESS_DENIED", resource_type="review_task").exists()
    assert (
        _client(author1)
        .post(f"/reviews/tasks/{task.pk}/result/", {"outcome": "NO_CHANGE", "comments": "x"})
        .status_code
        == 403
    )
    done = _client(rev1).post(
        f"/reviews/tasks/{task.pk}/result/", {"outcome": "UPDATE_REQUIRED", "comments": "sửa"}
    )
    assert done.status_code == 302
    detail = _client(author1).get(f"/reviews/tasks/{task.pk}/").content.decode()
    assert "Tạo phiên bản cập nhật" in detail
    created = _client(author1).post(
        f"/reviews/tasks/{task.pk}/new-version/", {"change_type": "MINOR", "change_reason": "theo rà soát"}
    )
    assert (
        created.status_code == 302 and PolicyVersion.objects.filter(review_result__isnull=False).count() == 1
    )
    assert f"/reviews/tasks/{task.pk}/" in _client(rev1).get("/reviews/schedule/").content.decode()


def test_schedule_page(effective, author1, rev1):
    Policy.objects.filter(pk=effective.policy_id).update(
        next_review_date=timezone.localdate() - timedelta(days=2)
    )
    page = _client(author1).get("/reviews/schedule/").content.decode()
    assert effective.policy.code in page and "Quá hạn (1)" in page


def test_business_errors_on_task_pages_show_a_message_not_500(effective, author1, rev1):
    """Browser QA BUG-02: a rejected task action must come back to the task page with a message."""
    task = _assign(effective, author1, rev1)
    page = f"/reviews/tasks/{task.pk}/"
    # Whitespace-only reason passes the browser's `required` but is refused by the service.
    owner = _client(author1)
    r = owner.post(f"{page}cancel/", {"reason": "   "})
    assert r.status_code == 302 and r.url == page
    assert PolicyReviewTask.objects.get(pk=task.pk).status == "OPEN"
    assert "Lý do hủy là bắt buộc." in owner.get(page).content.decode()
    # Same result posted twice (two tabs / back button): the second one is refused, not a 500.
    c = _client(rev1)
    assert c.post(f"{page}result/", {"outcome": "NO_CHANGE", "comments": "ok"}).status_code == 302
    again = c.post(f"{page}result/", {"outcome": "NO_CHANGE", "comments": "lần 2"})
    assert again.status_code == 302 and again.url == page
    assert PolicyReviewResult.objects.filter(task=task).count() == 1
