"""HTTP-level checks of the publish/distribution screens (review finding: the engine was tested,
the screens that drive it were not)."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.distribution.models import PolicyPublication, PolicyRecipient
from apps.policies.models import PolicyVersion

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def test_publish_queue_and_form_render_for_approver(approved, approver1):
    c = _client(approver1)
    page = c.get("/distribution/publish/")
    assert page.status_code == 200 and approved.policy.code in page.content.decode()
    form = c.get(f"/versions/{approved.pk}/publish/")
    assert form.status_code == 200 and "Ngày hiệu lực" in form.content.decode()


def test_publish_through_the_screen(approved, approver1, hr_emp):
    c = _client(approver1)
    today = timezone.localdate()
    r = c.post(
        f"/versions/{approved.pk}/publish/",
        {
            "effective_date": today.isoformat(),
            "ack_due_date": (today + timedelta(days=7)).isoformat(),
            "note": "ban hành",
            "distribute_all": "on",
        },
    )
    assert r.status_code == 302
    publication = PolicyPublication.objects.get(version=approved)
    assert r.url == f"/distribution/{publication.pk}/"
    assert PolicyVersion.objects.get(pk=approved.pk).status == "EFFECTIVE"
    assert PolicyRecipient.objects.filter(version=approved, user=hr_emp).exists()
    assert c.get(r.url).status_code == 200
    assert c.get("/distribution/publish/").status_code == 200  # queue now lists a published row


def test_publish_screen_shows_validation_errors(approved, approver1):
    c = _client(approver1)
    past = (timezone.localdate() - timedelta(days=1)).isoformat()
    r = c.post(f"/versions/{approved.pk}/publish/", {"effective_date": past, "distribute_all": "on"})
    assert r.status_code == 200 and "quá khứ" in r.content.decode()
    assert PolicyVersion.objects.get(pk=approved.pk).status == "APPROVED"


def test_publish_screen_for_non_approved_version_does_not_publish(make_policy, approver1):
    version = make_policy()
    from apps.policies.tests.helpers import force_status

    force_status(version, "PENDING_REVIEW")
    c = _client(approver1)
    r = c.post(
        f"/versions/{version.pk}/publish/",
        {"effective_date": timezone.localdate().isoformat(), "distribute_all": "on"},
    )
    assert r.status_code in (404, 200)  # invisible to the publisher or rejected by the engine
    assert PolicyVersion.objects.get(pk=version.pk).status == "PENDING_REVIEW"


def test_author_cannot_publish_through_the_screen(approved, author1):
    r = _client(author1).post(f"/versions/{approved.pk}/publish/", {"effective_date": "2030-01-01"})
    assert r.status_code == 403 and PolicyVersion.objects.get(pk=approved.pk).status == "APPROVED"


def test_publication_screen_filters_and_pagination(approved, approver1, make_user):
    for i in range(60):
        make_user(f"bulk{i}")
    _publish_all(approved, approver1)
    publication = PolicyPublication.objects.get(version=approved)
    c = _client(approver1)
    assert c.get(f"/distribution/{publication.pk}/?status=PENDING&page=2").status_code == 200
    assert c.get(f"/distribution/{publication.pk}/?status=%3Cscript%3E&department=abc").status_code == 200
    assert AuditLog.objects.filter(action="VERSION_PUBLISHED").exists()


def _publish_all(version, actor):
    from apps.workflow import engine

    engine.perform_transition(
        version_id=version.pk,
        action="publish",
        actor=actor,
        effective_date=timezone.localdate(),
        targets=[{"type": "ALL"}],
    )


def test_my_policies_screens_render_all_sections(approved, approver1, hr_emp):
    _publish_all(approved, approver1)
    c = _client(hr_emp)
    page = c.get("/me/policies/").content.decode()
    assert approved.policy.code in page and "Xác nhận tiếp nhận không chứng minh" in page
    rec = PolicyRecipient.objects.get(version=approved, user=hr_emp)
    detail = c.get(f"/me/policies/{rec.pk}/").content.decode()
    assert "Xác nhận tiếp nhận" in detail
