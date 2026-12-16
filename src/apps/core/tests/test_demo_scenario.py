"""T14.01: the 16-step demo of docs/archive/DEMO_SCENARIO.md, driven via HTTP on the seeded organisation."""

import csv
import io
from datetime import timedelta
from io import StringIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.distribution.models import PolicyRecipient
from apps.policies.models import Policy, PolicyCategory, PolicyVersion
from apps.policies.tests.conftest import private_media  # noqa: F401
from apps.workflow.models import ApprovalRequest, ReviewAssignment

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("private_media")]


def _as(username):
    client = Client()
    client.force_login(User.objects.get(username=username))
    return client


@pytest.fixture
def demo(settings):
    settings.DEMO_DATA_ENABLED = True
    call_command("seed_demo", stdout=StringIO())


def test_sixteen_step_demo(demo):
    today = timezone.localdate()
    author, reviewer, approver = _as("demo_author_sec"), _as("demo_reviewer_it"), _as("demo_approver1")
    # 1. Administrator reviews accounts and roles.
    admin = _as("demo_admin")
    assert admin.get("/admin-panel/users/").status_code == 200
    assert admin.get("/admin-panel/roles/").status_code == 200
    # 2. Author creates the password policy (draft v1.0).
    sec = User.objects.get(username="demo_author_sec").department
    r = author.post(
        "/policies/new/",
        {
            "code": "POL-201",
            "title": "Chính sách quản lý mật khẩu (demo)",
            "category": PolicyCategory.objects.get(code="ACCESS").pk,
            "classification": "INTERNAL",
            "owner_department": sec.pk,
            "applies_to_all": "on",
            "review_cycle_months": 12,
            "purpose": "Bảo vệ tài khoản người dùng.",
            "scope_text": "Toàn bộ nhân sự.",
            "content": "Mật khẩu tối thiểu 8 ký tự.",
        },
    )
    assert r.status_code == 302
    policy = Policy.objects.get(code="POL-201")
    version = policy.versions.get()
    assert version.status == "DRAFT"
    # 3. Author edits the draft and attaches a PDF.
    edit = {
        "title": version.title,
        "purpose": version.purpose,
        "scope_text": version.scope_text,
        "classification": "INTERNAL",
        "content": "Mật khẩu tối thiểu 12 ký tự, không dùng lại 5 mật khẩu gần nhất.",
        "lock_version": version.lock_version,
    }
    assert author.post(f"/versions/{version.pk}/edit/", edit).status_code == 302
    version.refresh_from_db()
    pdf = SimpleUploadedFile("quy-dinh.pdf", b"%PDF-1.7\n%%EOF\n", content_type="application/pdf")
    assert author.post(f"/versions/{version.pk}/attachments/", {"file": pdf}).status_code == 302
    assert version.attachments.count() == 1
    # 4. Submit for review.
    reviewer_user = User.objects.get(username="demo_reviewer_it")
    assert (
        author.post(
            f"/versions/{version.pk}/workflow/submit-review/", {"reviewers": [reviewer_user.pk]}
        ).status_code
        == 302
    )
    assert PolicyVersion.objects.get(pk=version.pk).status == "PENDING_REVIEW"
    # 5. Reviewer comments and requests a revision.
    assignment = ReviewAssignment.objects.get(reviewer=reviewer_user, review_request__version=version)
    reviewer.post(
        f"/workflow/reviews/{assignment.pk}/comment/",
        {"body": "Nên có quy định khóa tài khoản.", "section_ref": "Mục 2"},
    )
    reviewer.post(
        f"/workflow/reviews/{assignment.pk}/request-revision/",
        {"comment": "Bổ sung quy định khóa.", "section_ref": "Mục 2"},
    )
    assert PolicyVersion.objects.get(pk=version.pk).status == "REVISION_REQUIRED"
    # 6. Author revises and resubmits.
    version = PolicyVersion.objects.get(pk=version.pk)
    edit.update(
        content=edit["content"] + " Khóa tài khoản sau 5 lần nhập sai.", lock_version=version.lock_version
    )
    assert author.post(f"/versions/{version.pk}/edit/", edit).status_code == 302
    assert (
        author.post(
            f"/versions/{version.pk}/workflow/submit-review/", {"reviewers": [reviewer_user.pk]}
        ).status_code
        == 302
    )
    # 7. Reviewer completes the review.
    assignment = ReviewAssignment.objects.get(
        reviewer=reviewer_user, review_request__version=version, status="PENDING"
    )
    reviewer.post(f"/workflow/reviews/{assignment.pk}/complete/")
    assert PolicyVersion.objects.get(pk=version.pk).status == "REVIEWED"
    # 8. Author requests approval.
    approver_user = User.objects.get(username="demo_approver1")
    author.post(f"/versions/{version.pk}/workflow/submit-approval/", {"approver": approver_user.pk})
    assert PolicyVersion.objects.get(pk=version.pk).status == "PENDING_APPROVAL"
    # 9. Approver approves; the decision is signed over the content hash.
    request = ApprovalRequest.objects.get(version=version, status="PENDING")
    approver.post(f"/workflow/approvals/{request.pk}/approve/", {"comment": "Đồng ý ban hành."})
    version = PolicyVersion.objects.get(pk=version.pk)
    assert version.status == "APPROVED" and version.approved_hash == version.content_hash
    # 10. Approver publishes to the whole organisation.
    r = approver.post(
        f"/versions/{version.pk}/publish/",
        {
            "effective_date": today.isoformat(),
            "ack_due_date": (today + timedelta(days=14)).isoformat(),
            "note": "Ban hành lần đầu",
            "distribute_all": "on",
        },
    )
    assert r.status_code == 302
    assert PolicyVersion.objects.get(pk=version.pk).status == "EFFECTIVE"
    # 11. An employee sees the policy, reads it and confirms.
    emp = _as("demo_emp_hr1")
    assert "POL-201" in emp.get("/me/policies/").content.decode()
    row = PolicyRecipient.objects.get(version=version, user__username="demo_emp_hr1")
    assert emp.get(f"/me/policies/{row.pk}/").status_code == 200
    assert emp.post(f"/me/policies/{row.pk}/acknowledge/", {"confirm": "on"}).status_code == 302
    row.refresh_from_db()
    assert row.status == "ACKNOWLEDGED"
    # 12. Dashboard shows the acknowledgement rate.
    assert approver.get("/dashboard/").status_code == 200
    summary = approver.get("/api/v1/dashboard/summary").json()
    assert summary
    # 13. New version 1.1, comparison, full cycle; v1.0 becomes superseded.
    assert (
        author.post(
            f"/policies/{policy.pk}/new-version/",
            {"change_type": "MINOR", "change_reason": "Tăng độ dài mật khẩu"},
        ).status_code
        == 302
    )
    v11 = policy.versions.get(status="DRAFT")
    edit.update(content="Mật khẩu tối thiểu 14 ký tự.", lock_version=v11.lock_version)
    author.post(f"/versions/{v11.pk}/edit/", edit)
    author.post(f"/versions/{v11.pk}/workflow/submit-review/", {"reviewers": [reviewer_user.pk]})
    a11 = ReviewAssignment.objects.get(reviewer=reviewer_user, review_request__version=v11, status="PENDING")
    reviewer.post(f"/workflow/reviews/{a11.pk}/complete/")
    author.post(f"/versions/{v11.pk}/workflow/submit-approval/", {"approver": approver_user.pk})
    req11 = ApprovalRequest.objects.get(version=v11, status="PENDING")
    approver.post(f"/workflow/approvals/{req11.pk}/approve/", {"comment": "OK"})
    approver.post(
        f"/versions/{v11.pk}/publish/", {"effective_date": today.isoformat(), "distribute_all": "on"}
    )
    assert PolicyVersion.objects.get(pk=version.pk).status == "SUPERSEDED"
    assert PolicyVersion.objects.get(pk=v11.pk).status == "EFFECTIVE"
    diff = author.get(f"/policies/{policy.pk}/compare/?a={version.pk}&b={v11.pk}")
    assert diff.status_code == 200 and "14 ký tự" in diff.content.decode()
    # 14. Integrity check finds nothing wrong.
    auditor = _as("demo_auditor1")
    assert auditor.post("/integrity/run/").status_code == 302
    assert auditor.get("/integrity/").status_code == 200
    # 15. Auditor filters, exports and verifies the audit log.
    page = auditor.get("/audit/?action=POLICY_PUBLISHED")
    assert page.status_code == 200
    export = auditor.get("/audit/export/?format=csv")
    rows = list(csv.reader(io.StringIO(export.content.decode("utf-8-sig"))))
    assert export.status_code == 200 and len(rows) > 50
    assert auditor.post("/audit/verify/").status_code in (200, 302)
    assert AuditLog.objects.filter(action="AUDIT_CHAIN_VERIFIED", result="SUCCESS").exists()
    # 16. A periodic review is assigned, then the old demo policy is withdrawn.
    assert (
        approver.post(
            f"/policies/{policy.pk}/assign-review/",
            {
                "assignee": reviewer_user.pk,
                "due_date": (today + timedelta(days=30)).isoformat(),
                "note": "Rà soát hằng năm",
            },
        ).status_code
        == 302
    )
    target = PolicyVersion.objects.get(policy__code="POL-102", status="EFFECTIVE")
    r = _as("demo_approver2").post(
        f"/versions/{target.pk}/withdraw/",
        {
            "comment": "Thay bằng quy định mới.",
            "decision_number": "21/QĐ-ATTT",
            "decision_date": today.isoformat(),
            "confirm_code": "POL-102",
        },
    )
    assert r.status_code == 302
    assert PolicyVersion.objects.get(pk=target.pk).status == "WITHDRAWN"
    assert AuditLog.objects.filter(action="POLICY_WITHDRAWN", result="SUCCESS").exists()
