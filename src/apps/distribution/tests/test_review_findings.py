"""Regression tests for findings of the independent Phase 6 review (docs/archive/REVIEW_PHASE6.md)."""

from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.distribution import services
from apps.distribution.models import PolicyPublication, PolicyRecipient
from apps.policies.models import PolicyVersion
from apps.workflow import engine

pytestmark = pytest.mark.django_db


def _publish(version, actor, **kw):
    kw.setdefault("effective_date", timezone.localdate())
    return engine.perform_transition(version_id=version.pk, action="publish", actor=actor, **kw)


def test_f2_confidential_title_is_not_sent_by_email(
    make_policy, approve, approver1, hr_emp, settings, django_capture_on_commit_callbacks
):
    settings.EMAIL_ENABLED = True
    version = make_policy(classification="CONFIDENTIAL", title="Kế hoạch ứng phó sự cố tuyệt mật")
    approve(version)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        _publish(version, approver1, targets=[{"type": "USER", "user": hr_emp}])
    assert mail.outbox, "recipient should still be notified"
    for message in mail.outbox:
        assert "tuyệt mật" not in message.subject + message.body


def test_f3_one_failing_activation_does_not_block_the_others(
    approved, approver1, make_policy, approve, monkeypatch
):
    other = approve(make_policy(code="POL-102"))
    day = timezone.localdate() + timedelta(days=1)
    for version in (approved, other):
        _publish(version, approver1, effective_date=day, targets=[{"type": "ALL"}])
    real = engine.perform_transition

    def flaky(*, version_id, **kw):
        if version_id == min(approved.pk, other.pk):
            raise RuntimeError("simulated database failure")
        return real(version_id=version_id, **kw)

    monkeypatch.setattr(engine, "perform_transition", flaky)
    activated = engine.run_effective_transitions(today=day)
    assert activated == [max(approved.pk, other.pk)]
    assert PolicyVersion.objects.get(pk=max(approved.pk, other.pk)).status == "EFFECTIVE"


def test_f4_manual_reminder_has_a_cooldown(approved, approver1, make_user):
    users = [make_user(f"c{i}") for i in range(3)]
    _publish(approved, approver1, targets=[{"type": "USER", "user": u} for u in users])
    publication = PolicyPublication.objects.get(version=approved)
    owner = approved.policy.owner
    assert services.send_reminders(owner, publication) == 3
    assert services.send_reminders(owner, publication) == 0  # clicked again straight away
    PolicyRecipient.objects.update(last_reminded_at=timezone.now() - timedelta(hours=2))
    assert services.send_reminders(owner, publication) == 3


def test_f5_acknowledgement_lookup_by_user_is_indexed():
    from apps.distribution.models import Acknowledgement

    indexed = [tuple(i.fields) for i in Acknowledgement._meta.indexes]
    assert any(fields and fields[0] == "user" for fields in indexed)


@pytest.mark.tc("TC-NFR-07")
def test_publish_failure_midway_rolls_everything_back(approved, approver1, monkeypatch):
    from apps.audit.models import AuditLog
    from apps.distribution.models import PolicyRecipient

    def boom(*args, **kwargs):
        raise RuntimeError("simulated failure after the publication rows were written")

    monkeypatch.setattr(engine, "notify", boom)
    with pytest.raises(RuntimeError):
        _publish(approved, approver1, targets=[{"type": "ALL"}])
    version = PolicyVersion.objects.get(pk=approved.pk)
    assert version.status == "APPROVED" and version.published_at is None
    assert not PolicyPublication.objects.exists() and not PolicyRecipient.objects.exists()
    failure = AuditLog.objects.filter(action="VERSION_PUBLISHED", result="FAILURE").last()
    assert failure is not None and failure.failure_reason == "INTERNAL_ERROR"
    assert not AuditLog.objects.filter(action="VERSION_PUBLISHED", result="SUCCESS").exists()
