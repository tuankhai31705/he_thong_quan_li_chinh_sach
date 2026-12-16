"""Withdrawal (T14) and archive (T15): TC-RV-09..12."""

from datetime import timedelta

import pytest
from django.db import DatabaseError, transaction
from django.test import Client
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.distribution.models import PolicyRecipient
from apps.notifications.models import Notification
from apps.policies import services as policy_services
from apps.policies.models import Policy, PolicyVersion
from apps.reviews import services
from apps.reviews.models import PolicyReviewTask, PolicyWithdrawal
from apps.workflow import engine
from apps.workflow.models import WorkflowTransition

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _withdraw(version, actor, **kw):
    payload = {
        "comment": "Không còn phù hợp",
        "decision_number": "12/QĐ-ATTT",
        "decision_date": timezone.localdate(),
        "confirm_code": version.policy.code,
        **kw,
    }
    return engine.perform_transition(version_id=version.pk, action="withdraw", actor=actor, **payload)


def _code(version, actor, **kw):
    with pytest.raises(BusinessRuleViolation) as exc:
        _withdraw(version, actor, **kw)
    return exc.value.code


@pytest.fixture
def busy(effective, author1, rev1):
    """EFFECTIVE v1.0 with a draft v1.1 in progress and an OPEN review task."""
    draft = policy_services.create_new_version(
        author1, Policy.objects.get(pk=effective.policy_id), "MINOR", "Sửa"
    )
    task = services.assign_review_task(
        author1, Policy.objects.get(pk=effective.policy_id), rev1, timezone.localdate() + timedelta(days=3)
    )
    return effective, draft, task


@pytest.mark.tc("TC-RV-09")
def test_valid_withdrawal_cascades(busy, approver1):
    effective, draft, task = busy
    pending = PolicyRecipient.objects.filter(version=effective, status="PENDING").count()
    assert pending > 0
    _withdraw(effective, approver1)
    effective.refresh_from_db()
    policy = Policy.objects.get(pk=effective.policy_id)
    assert effective.status == "WITHDRAWN" and effective.withdrawn_at
    assert (
        policy.status == "WITHDRAWN" and policy.current_version_id is None and policy.next_review_date is None
    )
    draft.refresh_from_db()
    assert draft.status == "DISCARDED" and "thu hồi" in draft.discard_reason
    task.refresh_from_db()
    assert task.status == "CANCELLED" and task.closed_at
    assert not PolicyRecipient.objects.filter(version=effective, status="PENDING").exists()
    assert PolicyRecipient.objects.filter(version=effective, status="CANCELLED").count() == pending
    record = PolicyWithdrawal.objects.get(version=effective)
    assert record.decision_number == "12/QĐ-ATTT" and record.withdrawn_by_id == approver1.pk
    withdrawn = AuditLog.objects.get(action="POLICY_WITHDRAWN")
    assert withdrawn.result == "SUCCESS" and withdrawn.changes["decision_number"] == "12/QĐ-ATTT"
    assert AuditLog.objects.filter(action="REVIEW_TASK_CANCELLED").exists()
    assert Notification.objects.filter(kind="POLICY_WITHDRAWN").exists()
    assert WorkflowTransition.objects.filter(version=effective, action="withdraw").exists()


def test_confirmation_and_decision_fields_are_required(effective, approver1):
    assert _code(effective, approver1, confirm_code="POL-000") == ErrorCode.VALIDATION_ERROR
    assert _code(effective, approver1, comment=" ") == ErrorCode.VALIDATION_ERROR
    assert _code(effective, approver1, decision_number="") == ErrorCode.VALIDATION_ERROR
    assert (
        _code(effective, approver1, decision_date=timezone.localdate() + timedelta(days=1))
        == ErrorCode.VALIDATION_ERROR
    )
    assert _code(effective, approver1, decision_date=None) == ErrorCode.VALIDATION_ERROR
    effective.refresh_from_db()
    assert effective.status == "EFFECTIVE" and not PolicyWithdrawal.objects.exists()


@pytest.mark.tc("TC-RV-10")
def test_withdrawal_denied_without_permission_or_as_author(
    effective, author1, author2, hr_emp, rev1, make_user, approver1
):
    for user in (hr_emp, author1, author2, rev1):
        assert _code(effective, user) == ErrorCode.PERMISSION_DENIED
    dual = make_user("dual", "Policy Author", "Policy Approver")
    draft = policy_services.create_policy(
        dual,
        {
            "code": "POL-808",
            "category": effective.policy.category,
            "owner_department": effective.policy.owner_department,
            "applies_to_all": True,
            "scope_departments": [],
            "review_cycle_months": 12,
            "title": "Của dual",
            "purpose": "p",
            "scope_text": "s",
            "content": "c",
            "classification": "INTERNAL",
        },
    )
    # dual authored it, so approver1 approves/publishes and dual cannot withdraw it (SoD)
    from apps.workflow import engine as e

    e.perform_transition(version_id=draft.pk, action="submit_review", actor=dual, reviewers=[rev1])
    e.perform_transition(version_id=draft.pk, action="complete_review", actor=rev1)
    e.perform_transition(version_id=draft.pk, action="submit_approval", actor=dual, approver=approver1)
    e.perform_transition(version_id=draft.pk, action="approve", actor=approver1)
    e.perform_transition(
        version_id=draft.pk,
        action="publish",
        actor=approver1,
        effective_date=timezone.localdate(),
        targets=[{"type": "ALL"}],
    )
    draft.refresh_from_db()
    assert _code(draft, dual) == ErrorCode.SOD_VIOLATION
    assert draft.status == "EFFECTIVE"
    assert AuditLog.objects.filter(action="POLICY_WITHDRAWN", result="DENIED").count() == 5


def test_withdraw_published_also_withdraws_older_effective(effective, author1, rev1, approver1, approve):
    new = policy_services.create_new_version(
        author1, Policy.objects.get(pk=effective.policy_id), "MINOR", "x"
    )
    approve(new)
    engine.perform_transition(
        version_id=new.pk,
        action="publish",
        actor=approver1,
        effective_date=timezone.localdate() + timedelta(days=5),
        targets=[{"type": "ALL"}],
    )
    assert PolicyVersion.objects.get(pk=new.pk).status == "PUBLISHED"
    _withdraw(PolicyVersion.objects.get(pk=new.pk), approver1)
    assert PolicyVersion.objects.get(pk=new.pk).status == "WITHDRAWN"
    assert PolicyVersion.objects.get(pk=effective.pk).status == "WITHDRAWN"
    assert Policy.objects.get(pk=effective.policy_id).status == "WITHDRAWN"


def test_cannot_withdraw_twice_or_create_versions_afterwards(effective, author1, approver1):
    _withdraw(effective, approver1)
    assert _code(effective, approver1) == ErrorCode.INVALID_TRANSITION
    with pytest.raises(BusinessRuleViolation):
        policy_services.create_new_version(author1, Policy.objects.get(pk=effective.policy_id), "MINOR", "x")


@pytest.mark.tc("TC-RV-11")
def test_history_is_complete_and_immutable_after_withdrawal(busy, approver1, make_user):
    effective, draft, task = busy
    _withdraw(effective, approver1)
    auditor = make_user("auditor9", "Auditor")
    c = _client(auditor)
    assert c.get(f"/versions/{effective.pk}/").status_code == 200
    assert c.get(f"/versions/{draft.pk}/").status_code == 200
    assert c.get(f"/policies/{effective.policy_id}/").status_code == 200
    page = c.get("/reviews/withdrawals/")
    assert page.status_code == 200 and "12/QĐ-ATTT" in page.content.decode()
    record = PolicyWithdrawal.objects.get()
    with pytest.raises(DatabaseError), transaction.atomic():
        PolicyWithdrawal.objects.filter(pk=record.pk).update(reason="đổi")
    with pytest.raises(DatabaseError), transaction.atomic():
        PolicyWithdrawal.objects.filter(pk=record.pk).delete()
    with pytest.raises(DatabaseError), transaction.atomic():
        PolicyVersion.objects.filter(pk=effective.pk).delete()
    assert PolicyReviewTask.objects.filter(pk=task.pk).exists()


@pytest.mark.tc("TC-RV-12")
def test_archive_withdrawn_policy(effective, approver1, author1):
    _withdraw(effective, approver1)
    with pytest.raises(BusinessRuleViolation) as exc:
        engine.perform_transition(version_id=effective.pk, action="archive", actor=author1)
    assert exc.value.code == ErrorCode.PERMISSION_DENIED
    assert _client(author1).post(f"/versions/{effective.pk}/workflow/archive/").status_code == 403
    done = _client(approver1).post(f"/versions/{effective.pk}/workflow/archive/")
    assert done.status_code == 302
    effective.refresh_from_db()
    assert effective.status == "ARCHIVED" and effective.archived_at
    assert Policy.objects.get(pk=effective.policy_id).status == "ARCHIVED"
    assert AuditLog.objects.filter(action="VERSION_ARCHIVED").exists()
    c = _client(author1)
    assert c.get(f"/versions/{effective.pk}/edit/").status_code == 302  # read-only
    with pytest.raises(BusinessRuleViolation):
        engine.perform_transition(version_id=effective.pk, action="archive", actor=approver1)


def test_archive_superseded_keeps_policy_active(effective, author1, approver1, approve):
    new = policy_services.create_new_version(
        author1, Policy.objects.get(pk=effective.policy_id), "MINOR", "x"
    )
    approve(new)
    engine.perform_transition(
        version_id=new.pk,
        action="publish",
        actor=approver1,
        effective_date=timezone.localdate(),
        targets=[{"type": "ALL"}],
    )
    engine.perform_transition(version_id=effective.pk, action="archive", actor=approver1)
    assert PolicyVersion.objects.get(pk=effective.pk).status == "ARCHIVED"
    assert Policy.objects.get(pk=effective.policy_id).status == "ACTIVE"


def test_withdraw_http_flow(effective, author1, approver1, hr_emp):
    url = f"/versions/{effective.pk}/withdraw/"
    data = {
        "comment": "Hết hiệu lực",
        "decision_number": "01/QĐ",
        "decision_date": timezone.localdate().isoformat(),
        "confirm_code": effective.policy.code,
    }
    assert _client(hr_emp).get(url).status_code == 403
    assert _client(author1).post(url, data).status_code == 403
    # approver1 cannot see an unrelated draft but can see approved/published versions: this one is effective
    r = _client(approver1).post(url, {**data, "confirm_code": "WRONG"})
    assert r.status_code == 200 and PolicyVersion.objects.get(pk=effective.pk).status == "EFFECTIVE"
    done = _client(approver1).post(url, data)
    assert done.status_code == 302 and PolicyVersion.objects.get(pk=effective.pk).status == "WITHDRAWN"
