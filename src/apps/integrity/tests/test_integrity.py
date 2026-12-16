# ruff: noqa: F811
"""Integrity checks: TC-VC-09..12 (clean, tampered content, tampered file, tampered hash+signature)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, transaction
from django.test import Client

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessRuleViolation
from apps.core.tests.triggers import bypass
from apps.distribution.tests.conftest import (  # noqa: F401
    approve,
    approved,
    approver1,
    author1,
    author2,
    category,
    dept_hr,
    dept_it,
    hr_emp,
    it_emp,
    make_policy,
    policy_data,
    private_media,
    rev1,
)
from apps.integrity import services
from apps.integrity.models import IntegrityFinding, IntegrityRun
from apps.notifications.models import Notification
from apps.policies import services as policy_services
from apps.policies.models import PolicyVersion
from apps.policies.tests.test_attachments import PDF

pytestmark = pytest.mark.django_db


@pytest.fixture
def auditor(make_user):
    return make_user("auditor1", "Auditor")


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _kinds(run):
    return sorted(f.kind for f in run.findings.all())


@pytest.mark.tc("TC-VC-09")
def test_clean_data_has_no_findings(approved, auditor):
    run = services.run_integrity_check(auditor)
    assert run.versions_checked >= 1 and run.mismatch_count == 0 and not run.findings.exists()
    assert AuditLog.objects.filter(action="INTEGRITY_CHECK_RUN").exists()
    assert not AuditLog.objects.filter(action="INTEGRITY_MISMATCH").exists()
    assert services.open_findings(approved) == []


@pytest.mark.tc("TC-VC-10")
def test_tampered_content_detected(approved, auditor, make_user):
    admin = make_user("adm1", "Administrator")
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="Nội dung bị sửa lén")
    run = services.run_integrity_check(auditor, approved)
    assert _kinds(run) == ["CONTENT_HASH"]
    entry = AuditLog.objects.get(action="INTEGRITY_MISMATCH")
    assert entry.result == "FAILURE" and entry.category == "INTEGRITY"
    assert Notification.objects.filter(kind="integrity_mismatch", recipient=admin).exists()
    assert Notification.objects.filter(kind="integrity_mismatch", recipient=auditor).exists()
    assert [f.kind for f in services.open_findings(approved)] == ["CONTENT_HASH"]


@pytest.mark.tc("TC-VC-11")
def test_tampered_stored_file_detected(make_policy, author1, auditor, private_media):
    version = make_policy()
    attachment = policy_services.add_attachment(author1, version, SimpleUploadedFile("a.pdf", PDF))
    path = private_media / attachment.file.storage_path
    path.write_bytes(PDF + b"tamper")
    run = services.run_integrity_check(auditor, version)
    assert _kinds(run) == ["FILE_HASH"]
    path.unlink()
    assert _kinds(services.run_integrity_check(auditor, version)) == ["FILE_HASH"]  # missing file


@pytest.mark.tc("TC-VC-12")
def test_tampered_hash_and_approval_signature(approved, auditor):
    """Attacker rewrites content, content_hash and approved_hash consistently: only the HMAC signature
    on the approval decision exposes it."""
    from apps.policies.integrity import compute_content_hash

    bypass("policyversion_content")
    bypass("policyversion_approval")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="Đã sửa")
    approved.refresh_from_db()
    new_hash = compute_content_hash(approved)
    PolicyVersion.objects.filter(pk=approved.pk).update(content_hash=new_hash, approved_hash=new_hash)
    run = services.run_integrity_check(auditor, approved)
    assert _kinds(run) == ["APPROVAL_SIGNATURE"]


def test_tampered_decision_record_detected(approved, auditor):
    from apps.workflow.models import ApprovalDecision

    bypass("approvaldecision")
    ApprovalDecision.objects.update(comment="đã sửa", decision="REJECTED")
    run = services.run_integrity_check(auditor, approved)
    assert "APPROVAL_SIGNATURE" in _kinds(run)


def test_clean_rerun_clears_banner_but_keeps_history(approved, auditor):
    original = approved.content
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="x")
    services.run_integrity_check(auditor, approved)
    assert services.open_findings(approved)
    PolicyVersion.objects.filter(pk=approved.pk).update(content=original)  # restored
    services.run_integrity_check(auditor, approved)
    assert services.open_findings(approved) == []
    assert IntegrityRun.objects.count() == 2 and IntegrityFinding.objects.count() == 1


def test_notifications_deduplicated_within_24h(approved, auditor):
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="x")
    services.run_integrity_check(auditor, approved)
    first = Notification.objects.filter(kind="integrity_mismatch").count()
    services.run_integrity_check(auditor, approved)
    assert Notification.objects.filter(kind="integrity_mismatch").count() == first


def test_permission_required(approved, author1, hr_emp):
    for user in (author1, hr_emp):
        with pytest.raises(BusinessRuleViolation):
            services.run_integrity_check(user)
    assert IntegrityRun.objects.count() == 0


def test_runs_and_findings_are_append_only(approved, auditor):
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="x")
    run = services.run_integrity_check(auditor, approved)
    for model, obj in ((IntegrityRun, run), (IntegrityFinding, run.findings.first())):
        field = "mismatch_count" if model is IntegrityRun else "detail"
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.filter(pk=obj.pk).update(**{field: 0 if model is IntegrityRun else "x"})
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.filter(pk=obj.pk).delete()


def test_scheduled_command_runs_as_system(approved):
    from django.core.management import call_command

    call_command("verify_integrity")
    run = IntegrityRun.objects.get()
    assert run.scheduled and run.run_by.username == "system" and run.mismatch_count == 0


def test_views_and_banner(approved, auditor, author1, hr_emp, make_user):
    c = _client(auditor)
    assert c.get("/integrity/").status_code == 200
    assert _client(author1).get("/integrity/").status_code == 403
    assert _client(hr_emp).post("/integrity/run/").status_code == 403
    r = c.post("/integrity/run/")
    assert r.status_code == 302 and IntegrityRun.objects.count() == 1
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=approved.pk).update(content="x")
    assert c.post(f"/versions/{approved.pk}/verify/").status_code == 302
    page = c.get(f"/versions/{approved.pk}/")
    assert "Cảnh báo toàn vẹn" in page.content.decode() and "Kiểm tra toàn vẹn" in page.content.decode()
    assert "Cảnh báo toàn vẹn" in c.get(f"/policies/{approved.policy_id}/").content.decode()
    assert c.post("/versions/999999/verify/").status_code == 404
    # a user who cannot see the version gets 403 (no permission) rather than any finding
    assert _client(hr_emp).post(f"/versions/{approved.pk}/verify/").status_code == 403
