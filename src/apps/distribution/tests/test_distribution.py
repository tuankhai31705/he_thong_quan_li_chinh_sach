"""Module 04: publication, distribution, acknowledgement, reminders (TC-PB-01..16)."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.db import DatabaseError
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.core.dates import add_months
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.tests.triggers import bypass
from apps.distribution import services
from apps.distribution.models import Acknowledgement, PolicyPublication, PolicyRecipient
from apps.notifications.models import Notification
from apps.policies.models import Policy, PolicyVersion
from apps.workflow import engine

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _v(version):
    return PolicyVersion.objects.get(pk=version.pk)


def _publish(version, actor, **kw):
    kw.setdefault("effective_date", timezone.localdate())
    return engine.perform_transition(version_id=version.pk, action="publish", actor=actor, **kw)


def _code(version, actor, **kw):
    with pytest.raises(BusinessRuleViolation) as exc:
        _publish(version, actor, **kw)
    return exc.value.code


@pytest.fixture
def staff(make_user, dept_hr, dept_it):
    """hr_a, hr_b in HR; it_a in IT; fin outside any target."""
    return {
        "hr_a": make_user("hr_a", department=dept_hr),
        "hr_b": make_user("hr_b", department=dept_hr),
        "it_a": make_user("it_a", department=dept_it),
    }


# ------------------------------------------------------------------ publication


@pytest.mark.tc("TC-PB-01")
def test_publish_today_makes_effective_and_creates_recipients(approved, approver1, policy_data):
    _publish(approved, approver1, targets=[{"type": "ALL"}])
    v = _v(approved)
    policy = Policy.objects.get(pk=v.policy_id)
    assert v.status == "EFFECTIVE" and v.effective_at and v.published_at
    assert policy.status == "ACTIVE" and policy.current_version_id == v.pk
    assert policy.next_review_date == add_months(timezone.localdate(), 12)
    everyone = User.objects.filter(is_active=True, is_system=False).count()
    assert PolicyRecipient.objects.filter(version=v).count() == everyone
    assert Notification.objects.filter(kind="POLICY_EFFECTIVE").count() == everyone
    assert AuditLog.objects.filter(action="VERSION_PUBLISHED").exists()
    assert AuditLog.objects.filter(action="VERSION_EFFECTIVE").exists()
    assert AuditLog.objects.filter(action="DISTRIBUTION_CREATED").exists()


@pytest.mark.tc("TC-PB-02")
def test_future_publication_activates_on_the_day(approved, approver1, staff):
    day = timezone.localdate() + timedelta(days=3)
    _publish(approved, approver1, effective_date=day, targets=[{"type": "ALL"}])
    assert _v(approved).status == "PUBLISHED"
    assert not Notification.objects.filter(kind="POLICY_EFFECTIVE").exists()  # not before the date
    assert engine.run_effective_transitions(today=day - timedelta(days=1)) == []
    assert _v(approved).status == "PUBLISHED"
    assert engine.run_effective_transitions(today=day) == [approved.pk]
    v = _v(approved)
    assert v.status == "EFFECTIVE" and Policy.objects.get(pk=v.policy_id).current_version_id == v.pk
    assert Policy.objects.get(pk=v.policy_id).next_review_date == add_months(day, 12)
    assert Notification.objects.filter(kind="POLICY_EFFECTIVE", recipient=staff["hr_a"]).count() == 1
    assert engine.run_effective_transitions(today=day) == []  # idempotent


@pytest.mark.tc("TC-PB-03")
def test_only_approved_can_be_published(make_policy, author1, rev1, approver1):
    version = make_policy()
    engine.perform_transition(version_id=version.pk, action="submit_review", actor=author1, reviewers=[rev1])
    engine.perform_transition(version_id=version.pk, action="complete_review", actor=rev1)
    assert _v(version).status == "REVIEWED"
    assert _code(version, approver1) == ErrorCode.INVALID_TRANSITION


@pytest.mark.tc("TC-PB-04")
def test_content_or_signature_tampering_blocks_publication(approved, approver1):
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="Nội dung bị sửa trái phép")
    assert _code(approved, approver1, targets=[{"type": "ALL"}]) == ErrorCode.INTEGRITY_MISMATCH
    assert _v(approved).status == "APPROVED" and not PolicyPublication.objects.exists()
    assert AuditLog.objects.filter(category="INTEGRITY", action="INTEGRITY_MISMATCH").exists()


@pytest.mark.tc("TC-PB-04")
def test_signature_tampering_blocks_publication(approved, approver1):
    from apps.workflow.models import ApprovalDecision

    bypass("approvaldecision")
    ApprovalDecision.objects.update(signature="0" * 64)
    assert _code(approved, approver1, targets=[{"type": "ALL"}]) == ErrorCode.INTEGRITY_MISMATCH
    assert _v(approved).status == "APPROVED"


@pytest.mark.tc("TC-PB-05")
def test_author_cannot_publish_own_version(make_user, dept_hr, make_policy):
    both = make_user("author_app", "Policy Author", "Policy Approver", department=dept_hr)
    own = make_policy(both)
    from apps.policies.tests.helpers import force_status

    force_status(own, "PENDING_APPROVAL")
    PolicyVersion.objects.filter(pk=own.pk).update(
        status="APPROVED", approved_hash=own.content_hash, approved_by=both, approved_at=timezone.now()
    )
    assert _code(own, both, targets=[{"type": "ALL"}]) == ErrorCode.SOD_VIOLATION
    assert _v(own).status == "APPROVED" and not PolicyPublication.objects.exists()


@pytest.mark.tc("TC-PB-06")
def test_past_effective_date_rejected(approved, approver1):
    past = timezone.localdate() - timedelta(days=1)
    assert _code(approved, approver1, effective_date=past) == ErrorCode.VALIDATION_ERROR
    assert _code(approved, approver1, effective_date=None) == ErrorCode.VALIDATION_ERROR
    assert _v(approved).status == "APPROVED"


def test_ack_due_before_effective_date_rejected(approved, approver1):
    due = timezone.localdate() - timedelta(days=2)
    assert _code(approved, approver1, ack_due_date=due) == ErrorCode.VALIDATION_ERROR


@pytest.mark.tc("TC-PB-07")
def test_distribution_union_without_duplicates(approved, approver1, staff, make_user, dept_hr, dept_it):
    reviewer_role = Group.objects.get(name="Policy Reviewer")
    emp_it = make_user("emp_it", "Policy Reviewer", department=dept_it)
    fin = make_user("emp_fin")
    specs = [
        {"type": "DEPARTMENT", "department": dept_hr},
        {"type": "ROLE", "group": reviewer_role},
        {"type": "USER", "user": emp_it},
    ]
    _publish(approved, approver1, targets=specs)
    got = set(PolicyRecipient.objects.filter(version=approved).values_list("user__username", flat=True))
    expected = (
        set(
            User.objects.filter(is_active=True, is_system=False)
            .filter(department=dept_hr)
            .values_list("username", flat=True)
        )
        | set(User.objects.filter(groups=reviewer_role, is_active=True).values_list("username", flat=True))
        | {"emp_it"}
    )
    assert got == expected and "emp_fin" not in got and fin.username not in got
    assert PolicyRecipient.objects.filter(version=approved).count() == len(got)  # no duplicates


def test_default_targets_follow_policy_scope(approved, approver1, staff):
    _publish(approved, approver1)  # policy scope = HR department only
    users = set(PolicyRecipient.objects.filter(version=approved).values_list("user__username", flat=True))
    assert "hr_a" in users and "it_a" not in users


def test_system_and_inactive_users_never_become_recipients(approved, approver1, make_user):
    inactive = make_user("gone")
    User.objects.filter(pk=inactive.pk).update(is_active=False)
    _publish(approved, approver1, targets=[{"type": "ALL"}])
    names = set(PolicyRecipient.objects.filter(version=approved).values_list("user__username", flat=True))
    assert "system" not in names and "gone" not in names


# ------------------------------------------------------------------ acknowledgement


@pytest.fixture
def live(approved, approver1, staff):
    _publish(approved, approver1, targets=[{"type": "ALL"}])
    return _v(approved)


def _recipient(version, user):
    return PolicyRecipient.objects.get(version=version, user=user)


@pytest.mark.tc("TC-PB-08")
def test_outsider_cannot_see_or_ack_for_others(approved, approver1, staff, make_user):
    _publish(approved, approver1, targets=[{"type": "USER", "user": staff["hr_a"]}])
    outsider = staff["it_a"]
    page = _client(outsider).get("/me/policies/").content.decode()
    assert approved.policy.code not in page
    other = _recipient(approved, staff["hr_a"])
    c = _client(outsider)
    assert c.get(f"/me/policies/{other.pk}/").status_code == 404
    assert c.post(f"/me/policies/{other.pk}/acknowledge/", {"confirm": "on"}).status_code == 404
    assert not Acknowledgement.objects.exists()
    assert AuditLog.objects.filter(action="ACCESS_DENIED", resource_type="policy_recipient").exists()


@pytest.mark.tc("TC-PB-09")
def test_acknowledge_records_user_version_hash_ip(live, staff):
    user = staff["hr_a"]
    rec = _recipient(live, user)
    c = _client(user)
    assert live.title in c.get(f"/me/policies/{rec.pk}/").content.decode()
    r = c.post(f"/me/policies/{rec.pk}/acknowledge/", {"confirm": "on"}, REMOTE_ADDR="203.0.113.7")
    assert r.status_code == 302
    ack = Acknowledgement.objects.get()
    assert (ack.user_id, ack.version_id, ack.content_hash, ack.ip_address) == (
        user.pk,
        live.pk,
        live.content_hash,
        "203.0.113.7",
    )
    rec.refresh_from_db()
    assert rec.status == "ACKNOWLEDGED"
    assert AuditLog.objects.filter(action="ACK_RECORDED", actor_id=user.pk).exists()


def test_ack_needs_the_checkbox(live, staff):
    rec = _recipient(live, staff["hr_a"])
    _client(staff["hr_a"]).post(f"/me/policies/{rec.pk}/acknowledge/", {})
    assert not Acknowledgement.objects.exists()


@pytest.mark.tc("TC-PB-10")
def test_ack_ignores_user_id_in_request(live, staff):
    me, other = staff["hr_a"], staff["it_a"]
    rec = _recipient(live, me)
    _client(me).post(
        f"/me/policies/{rec.pk}/acknowledge/", {"confirm": "on", "user_id": other.pk, "user": other.pk}
    )
    assert Acknowledgement.objects.get().user_id == me.pk
    assert not Acknowledgement.objects.filter(user=other).exists()


@pytest.mark.tc("TC-PB-11")
def test_repeated_ack_is_idempotent(live, staff):
    rec = _recipient(live, staff["hr_a"])
    c = _client(staff["hr_a"])
    for _ in range(2):
        c.post(f"/me/policies/{rec.pk}/acknowledge/", {"confirm": "on"})
    assert Acknowledgement.objects.count() == 1
    with pytest.raises(BusinessRuleViolation) as exc:
        services.acknowledge(staff["hr_a"], rec.pk, confirmed=True)
    assert exc.value.code == ErrorCode.ALREADY_PROCESSED


def test_cannot_ack_before_effective(approved, approver1, staff):
    _publish(
        approved,
        approver1,
        effective_date=timezone.localdate() + timedelta(days=5),
        targets=[{"type": "ALL"}],
    )
    rec = _recipient(approved, staff["hr_a"])
    with pytest.raises(BusinessRuleViolation) as exc:
        services.acknowledge(staff["hr_a"], rec.pk, confirmed=True)
    assert exc.value.code == ErrorCode.INVALID_TRANSITION


def test_acknowledgements_are_append_only(live, staff):
    rec = _recipient(live, staff["hr_a"])
    services.acknowledge(staff["hr_a"], rec.pk, confirmed=True)
    with pytest.raises(DatabaseError):
        Acknowledgement.objects.update(content_hash="f" * 64)
    with pytest.raises(DatabaseError):
        Acknowledgement.objects.all().delete()


# ------------------------------------------------------------------ statistics and reminders


@pytest.mark.tc("TC-PB-12")
def test_ack_rate(approved, approver1, make_user):
    users = [make_user(f"u{i}") for i in range(10)]
    _publish(approved, approver1, targets=[{"type": "USER", "user": u} for u in users])
    for u in users[:4]:
        services.acknowledge(u, _recipient(approved, u).pk, confirmed=True)
    summary = services.ack_summary(approved)
    assert summary == {"total": 10, "acknowledged": 4, "pending": 6, "rate": 40.0}
    publication = PolicyPublication.objects.get(version=approved)
    page = _client(approver1).get(f"/distribution/{publication.pk}/").content.decode()
    assert "40,00%" in page or "40.00%" in page


@pytest.mark.tc("TC-PB-13")
def test_manual_reminder_notifies_and_emails_only_pending(
    approved, approver1, make_user, settings, django_capture_on_commit_callbacks
):
    settings.EMAIL_ENABLED = True
    users = [make_user(f"r{i}") for i in range(8)]
    with django_capture_on_commit_callbacks(execute=True):
        _publish(approved, approver1, targets=[{"type": "USER", "user": u} for u in users])
    for u in users[:2]:
        services.acknowledge(u, _recipient(approved, u).pk, confirmed=True)
    mail.outbox.clear()
    publication = PolicyPublication.objects.get(version=approved)
    owner = approved.policy.owner
    with django_capture_on_commit_callbacks(execute=True):
        sent = services.send_reminders(owner, publication)
    assert sent == 6 and len(mail.outbox) == 6
    assert Notification.objects.filter(kind="ACK_REMINDER").count() == 6
    assert not Notification.objects.filter(kind="ACK_REMINDER", recipient__in=users[:2]).exists()
    assert _recipient(approved, users[5]).reminder_count == 1
    assert _recipient(approved, users[0]).reminder_count == 0


def test_automatic_reminders_respect_deadline_and_interval(approved, approver1, make_user, settings):
    u = make_user("late")
    day = timezone.localdate()
    _publish(
        approved,
        approver1,
        ack_due_date=day + timedelta(days=settings.ACK_REMINDER_DAYS_BEFORE + 10),
        targets=[{"type": "USER", "user": u}],
    )
    assert services.run_automatic_reminders() == 0  # deadline still far away
    PolicyPublication.objects.update(ack_due_date=day + timedelta(days=1))
    assert services.run_automatic_reminders() == 1
    assert services.run_automatic_reminders() == 0  # reminded within the interval
    PolicyRecipient.objects.update(last_reminded_at=timezone.now() - timedelta(hours=30))
    assert services.run_automatic_reminders() == 1


@pytest.mark.tc("TC-PB-15")
def test_email_failure_does_not_block_publication(
    approved, approver1, staff, settings, django_capture_on_commit_callbacks
):
    settings.EMAIL_ENABLED = True
    settings.EMAIL_BACKEND = "apps.distribution.tests.failing_backend.FailingEmailBackend"
    with django_capture_on_commit_callbacks(execute=True):
        _publish(approved, approver1, targets=[{"type": "ALL"}])
    assert _v(approved).status == "EFFECTIVE"
    assert AuditLog.objects.filter(action="NOTIFICATION_FAILED", result="FAILURE").exists()
    assert Notification.objects.exclude(email_error="").exists()


# ------------------------------------------------------------------ supersede, scope, management


@pytest.mark.tc("TC-PB-14")
def test_new_version_supersedes_and_acks_do_not_carry_over(
    approved, approver1, staff, make_policy, approve, author1, policy_data
):
    _publish(approved, approver1, targets=[{"type": "ALL"}])
    hr = staff["hr_a"]
    services.acknowledge(hr, _recipient(approved, hr).pk, confirmed=True)
    pending_old = _recipient(approved, staff["hr_b"])
    assert pending_old.status == "PENDING"
    # second version of the same policy (T16 arrives in Phase 7: build it directly)
    v2 = PolicyVersion.objects.create(
        policy=approved.policy,
        major=1,
        minor=1,
        status="DRAFT",
        title="v2",
        purpose="p",
        scope_text="s",
        content="Nội dung mới",
        classification="INTERNAL",
        change_type="MINOR",
        change_reason="Cập nhật",
        based_on=approved,
        created_by=author1,
        content_hash="0" * 64,
    )
    from apps.policies.integrity import compute_content_hash

    PolicyVersion.objects.filter(pk=v2.pk).update(content_hash=compute_content_hash(v2))
    v2.refresh_from_db()
    approve(v2)
    _publish(v2, approver1, targets=[{"type": "ALL"}])
    old = _v(approved)
    assert old.status == "SUPERSEDED" and old.superseded_by_id == v2.pk
    assert Policy.objects.get(pk=v2.policy_id).current_version_id == v2.pk
    pending_old.refresh_from_db()
    assert pending_old.status == "CANCELLED"
    assert _recipient(approved, hr).status == "ACKNOWLEDGED"  # old ack preserved
    assert Acknowledgement.objects.filter(version=approved, user=hr).count() == 1
    fresh = _recipient(v2, hr)
    assert fresh.status == "PENDING" and not Acknowledgement.objects.filter(version=v2).exists()
    assert AuditLog.objects.filter(action="VERSION_SUPERSEDED").exists()


def test_confidential_visible_only_to_recipients(make_policy, approve, approver1, staff, policy_data):
    version = make_policy(classification="CONFIDENTIAL", scope_departments=[], applies_to_all=True)
    approve(version)
    _publish(version, approver1, targets=[{"type": "USER", "user": staff["hr_a"]}])
    assert _client(staff["hr_a"]).get(f"/versions/{version.pk}/").status_code == 200
    assert _client(staff["hr_b"]).get(f"/versions/{version.pk}/").status_code == 404
    assert _client(staff["hr_b"]).get(f"/policies/{version.policy_id}/").status_code == 404


@pytest.mark.tc("TC-PB-16")
def test_history_screens(approved, approver1, staff):
    _publish(approved, approver1, targets=[{"type": "ALL"}])
    hr = staff["hr_a"]
    services.acknowledge(hr, _recipient(approved, hr).pk, confirmed=True)
    mine = _client(hr).get("/me/acknowledgements/").content.decode()
    assert approved.policy.code in mine
    assert approved.policy.code not in _client(staff["hr_b"]).get("/me/acknowledgements/").content.decode()
    publication = PolicyPublication.objects.get(version=approved)
    page = _client(approver1).get(f"/distribution/{publication.pk}/").content.decode()
    assert "Toàn tổ chức" in page


def test_add_targets_after_publication_and_scope_rules(approved, approver1, staff, author2, make_user):
    _publish(approved, approver1, targets=[{"type": "USER", "user": staff["hr_a"]}])
    publication = PolicyPublication.objects.get(version=approved)
    owner = approved.policy.owner
    c = _client(owner)
    r = c.post(f"/distribution/{publication.pk}/add-targets/", {"users": [staff["it_a"].pk]})
    assert r.status_code == 302
    assert _recipient(approved, staff["it_a"]).status == "PENDING"
    assert Notification.objects.filter(recipient=staff["it_a"], kind="POLICY_EFFECTIVE").exists()
    assert AuditLog.objects.filter(action="DISTRIBUTION_TARGETS_ADDED").exists()
    # an author who is not the owner: allowed permission but outside scope -> 404 on read
    assert _client(author2).get(f"/distribution/{publication.pk}/").status_code == 404
    assert _client(author2).post(f"/distribution/{publication.pk}/remind/").status_code == 404
    # employee lacks the permission altogether
    assert _client(staff["hr_a"]).get(f"/distribution/{publication.pk}/").status_code == 403
