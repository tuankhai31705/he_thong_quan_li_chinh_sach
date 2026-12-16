"""T14.01: the six safety scenarios of docs/archive/DEMO_SCENARIO.md on the seeded organisation."""

from io import StringIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.audit.tests.helpers import audit_triggers_disabled
from apps.audit.verification import run_verification
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.tests.triggers import bypass
from apps.integrity.services import run_integrity_check
from apps.policies.models import Policy, PolicyVersion
from apps.policies.tests.conftest import private_media  # noqa: F401
from apps.workflow import engine

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("private_media")]


@pytest.fixture
def demo(settings):
    settings.DEMO_DATA_ENABLED = True
    call_command("seed_demo", stdout=StringIO())


def _as(username):
    client = Client()
    client.force_login(User.objects.get(username=username))
    return client


def test_s1_author_cannot_review_own_version(demo):
    version = PolicyVersion.objects.get(policy__code="POL-108")  # authored by demo_author_it
    author = User.objects.get(username="demo_author_it")
    with pytest.raises(BusinessRuleViolation) as exc:
        engine.perform_transition(
            version_id=version.pk, action="submit_review", actor=author, reviewers=[author]
        )
    assert exc.value.code == ErrorCode.SOD_VIOLATION


def test_s2_employee_cannot_open_other_departments_confidential_policy(demo):
    confidential = Policy.objects.get(code="POL-103")
    assert _as("demo_emp_hr1").get(f"/policies/{confidential.pk}/").status_code == 404
    assert _as("demo_emp_it1").get(f"/policies/{confidential.pk}/").status_code == 200


def test_s3_database_tampering_with_approved_content_is_detected(demo):
    effective = PolicyVersion.objects.get(policy__code="POL-103", status="EFFECTIVE")
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=effective.pk).update(content=effective.content + " (sửa trái phép)")
    run = run_integrity_check(User.objects.get(username="demo_auditor1"))
    assert run.mismatch_count >= 1


def test_s4_editing_the_audit_log_is_detected(demo):
    assert run_verification().ok
    with audit_triggers_disabled() as cursor:
        cursor.execute("UPDATE audit_auditlog SET action = 'LOGIN_SUCCESS' WHERE sequence = 5")
    assert not run_verification().ok


def test_s5_malicious_upload_is_rejected(demo):
    draft = PolicyVersion.objects.get(policy__code="POL-108")
    fake = SimpleUploadedFile("bao-cao.pdf", b"MZ\x90\x00" + b"\0" * 64, content_type="application/pdf")
    r = _as("demo_author_it").post(f"/versions/{draft.pk}/attachments/", {"file": fake})
    assert r.status_code == 302
    assert draft.attachments.count() == 0


def test_s6_brute_force_locks_the_account(demo, client):
    for _ in range(5):
        client.post("/accounts/login/", {"username": "demo_emp_hr1", "password": "sai-mat-khau-1"})
    assert (
        client.post(
            "/accounts/login/", {"username": "demo_emp_hr1", "password": "sai-mat-khau-1"}
        ).status_code
        == 429
    )
