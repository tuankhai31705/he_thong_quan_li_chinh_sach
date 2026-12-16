"""Version control (Module 05): TC-VC-01..06, 14 and the compare view."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.policies import diff, services
from apps.policies.models import Policy, PolicyAttachment, PolicyVersion

from .helpers import force_effective, force_status
from .test_attachments import PDF

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _code(call, *args, **kwargs):
    with pytest.raises(BusinessRuleViolation) as exc:
        call(*args, **kwargs)
    return exc.value.code


@pytest.fixture
def effective(make_policy, approver1):
    return force_effective(make_policy(), approver1)


@pytest.mark.tc("TC-VC-01")
def test_minor_then_major_numbering(effective, author1, approver1):
    minor = services.create_new_version(author1, effective.policy, "MINOR", "Làm rõ điều khoản")
    assert (minor.major, minor.minor, minor.status) == (1, 1, "DRAFT")
    assert minor.based_on_id == effective.pk and minor.change_reason == "Làm rõ điều khoản"
    force_status(effective, "SUPERSEDED")
    force_effective(minor, approver1)
    major = services.create_new_version(author1, effective.policy, "MAJOR", "Thay đổi lớn")
    assert (major.major, major.minor) == (2, 0)


@pytest.mark.tc("TC-VC-01")
def test_new_version_copies_content_and_attachments(make_policy, author1, approver1):
    draft = make_policy()
    services.add_attachment(author1, draft, SimpleUploadedFile("a.pdf", PDF))
    effective = force_effective(draft, approver1)
    stored_id = effective.attachments.get().file_id
    new = services.create_new_version(author1, effective.policy, "MINOR", "Bổ sung")
    assert new.content == effective.content and new.title == effective.title
    assert [a.file_id for a in new.attachments.all()] == [stored_id]
    assert new.content_hash != ""
    assert AuditLog.objects.filter(action="VERSION_CREATED", result="SUCCESS").exists()


def test_reason_and_type_required(effective, author1):
    assert (
        _code(services.create_new_version, author1, effective.policy, "MINOR", "  ")
        == ErrorCode.VALIDATION_ERROR
    )
    assert (
        _code(services.create_new_version, author1, effective.policy, "INITIAL", "x")
        == ErrorCode.VALIDATION_ERROR
    )
    assert (
        _code(services.create_new_version, author1, effective.policy, "MINOR", "x" * 2001)
        == ErrorCode.VALIDATION_ERROR
    )


@pytest.mark.tc("TC-VC-02")
def test_only_one_in_progress_version(effective, author1):
    services.create_new_version(author1, effective.policy, "MINOR", "Lần một")
    assert (
        _code(services.create_new_version, author1, effective.policy, "MINOR", "Lần hai")
        == "IN_PROGRESS_EXISTS"
    )


@pytest.mark.tc("TC-VC-02")
def test_in_progress_blocks_even_when_approved(effective, author1, approver1):
    new = services.create_new_version(author1, effective.policy, "MINOR", "x")
    force_status(new, "PENDING_APPROVAL")
    PolicyVersion.objects.filter(pk=new.pk).update(
        status="APPROVED", approved_hash=new.content_hash, approved_by=approver1, approved_at=timezone.now()
    )
    assert _code(services.create_new_version, author1, effective.policy, "MINOR", "y") == "IN_PROGRESS_EXISTS"


@pytest.mark.tc("TC-VC-03")
def test_current_version_stays_effective_while_draft_in_progress(effective, author1):
    services.create_new_version(author1, effective.policy, "MINOR", "x")
    effective.policy.refresh_from_db()
    assert effective.policy.current_version_id == effective.pk
    effective.refresh_from_db()
    assert effective.status == "EFFECTIVE"


@pytest.mark.tc("TC-VC-06")
def test_editing_effective_version_is_rejected(effective, author1):
    assert _code(services.save_draft, author1, effective, {"title": "x"}, effective.lock_version) is not None
    assert _client(author1).get(f"/versions/{effective.pk}/edit/").status_code == 302
    effective.refresh_from_db()
    assert effective.title != "x"


@pytest.mark.tc("TC-VC-04")
def test_superseded_version_is_readable_and_read_only(effective, author1):
    force_status(effective, "SUPERSEDED")
    c = _client(author1)
    page = c.get(f"/versions/{effective.pk}/")
    assert page.status_code == 200 and "chỉ đọc" in page.content.decode()
    assert c.get(f"/versions/{effective.pk}/edit/").status_code == 302


def test_withdrawn_or_archived_policy_cannot_get_new_version(effective, author1):
    Policy.objects.filter(pk=effective.policy_id).update(status="WITHDRAWN", current_version=None)
    effective.policy.refresh_from_db()
    assert (
        _code(services.create_new_version, author1, effective.policy, "MINOR", "x")
        == ErrorCode.INVALID_TRANSITION
    )


def test_only_owner_or_creator_can_create(effective, author2, approver1):
    assert (
        _code(services.create_new_version, author2, effective.policy, "MINOR", "x")
        == ErrorCode.PERMISSION_DENIED
    )
    assert (
        _code(services.create_new_version, approver1, effective.policy, "MINOR", "x")
        == ErrorCode.PERMISSION_DENIED
    )


def test_employee_denied_and_audited(effective, hr_emp):
    assert (
        _code(services.create_new_version, hr_emp, effective.policy, "MINOR", "x")
        == ErrorCode.PERMISSION_DENIED
    )
    assert AuditLog.objects.filter(action="VERSION_CREATED", result="DENIED").exists()


def test_new_version_http_flow(effective, author1, author2, hr_emp):
    url = f"/policies/{effective.policy_id}/new-version/"
    assert _client(author1).get(url).status_code == 200
    r = _client(author1).post(url, {"change_type": "MINOR", "change_reason": "Cập nhật"})
    new = PolicyVersion.objects.get(policy=effective.policy, status="DRAFT")
    assert r.status_code == 302 and r.url == f"/versions/{new.pk}/"
    assert _client(author1).post(url, {"change_type": "MINOR", "change_reason": ""}).status_code == 200
    assert _client(hr_emp).post(url, {"change_type": "MINOR", "change_reason": "x"}).status_code == 403
    assert _client(author2).post(url, {"change_type": "MINOR", "change_reason": "x"}).status_code in (
        403,
        404,
    )
    assert _client(author1).post("/policies/999999/new-version/", {}).status_code == 404


@pytest.mark.tc("TC-VC-14")
def test_concurrent_save_gets_stale_lock(make_policy, author1):
    version = make_policy()
    services.save_draft(author1, version, {"title": "A"}, version.lock_version)
    assert _code(services.save_draft, author1, version, {"title": "B"}, version.lock_version) == "STALE_LOCK"


@pytest.mark.tc("TC-VC-05")
def test_diff_counts_changes_and_metadata(effective, author1):
    new = services.create_new_version(author1, effective.policy, "MINOR", "x")
    services.save_draft(
        author1,
        new,
        {"title": "Tiêu đề mới", "content": effective.content.replace("12", "14") + "\n\nThêm dòng."},
        new.lock_version,
    )
    new.refresh_from_db()
    d = diff.line_diff(effective.content, new.content)
    assert not d["identical"] and d["added"] >= 2 and d["removed"] >= 1 and d["changes"] == 1
    rows = {r["label"]: r for r in diff.metadata_diff(effective, new)}
    assert rows["Tên chính sách"]["changed"] and not rows["Mục đích"]["changed"]
    assert diff.line_diff("a\nb", "a\nb")["identical"]


@pytest.mark.tc("TC-VC-05")
def test_compare_view_rules(effective, author1, hr_emp, approver1):
    new = services.create_new_version(author1, effective.policy, "MINOR", "x")
    base = f"/policies/{effective.policy_id}/compare/"
    c = _client(author1)
    ok = c.get(f"{base}?a={new.pk}&b={effective.pk}")
    assert ok.status_code == 200
    assert c.get(f"{base}?a={effective.pk}&b={effective.pk}").status_code == 404
    assert c.get(f"{base}?a=x&b=1").status_code == 404
    assert c.get(f"{base}?a={new.pk}").status_code == 404
    assert _client(hr_emp).get(f"{base}?a={new.pk}&b={effective.pk}").status_code == 404
    other = force_effective(services.create_policy(author1, _other_data(effective)), approver1)
    assert c.get(f"{base}?a={new.pk}&b={other.pk}").status_code == 404  # version of another policy


def _other_data(effective):
    policy = effective.policy
    return {
        "code": "POL-202",
        "category": policy.category,
        "owner_department": policy.owner_department,
        "applies_to_all": True,
        "scope_departments": [],
        "review_cycle_months": 12,
        "title": "Khác",
        "purpose": "p",
        "scope_text": "s",
        "content": "c",
        "classification": "INTERNAL",
    }


def test_attachment_upload_still_blocked_on_effective(effective, author1):
    r = _client(author1).post(
        f"/versions/{effective.pk}/attachments/", {"file": SimpleUploadedFile("a.pdf", PDF)}
    )
    assert (
        r.status_code in (302, 403, 409) and not PolicyAttachment.objects.filter(version=effective).exists()
    )


def test_line_diff_is_bounded_on_repetitive_documents():
    """Review finding R-01: exact difflib matching was quadratic (10k two-symbol lines ≈ 17 s)."""
    import random
    import time

    from apps.policies.diff import MAX_DIFF_LINES, line_diff

    rng = random.Random(1)
    a = "\n".join(rng.choice("ab") for _ in range(20_000))
    b = "\n".join(rng.choice("ab") for _ in range(20_000))
    start = time.perf_counter()
    result = line_diff(a, b)
    assert time.perf_counter() - start < 3 and result["changes"] > 0 and not result["too_large"]
    huge = "\n".join("x" for _ in range(MAX_DIFF_LINES + 1))
    assert line_diff(huge, "y")["too_large"] is True
    small = line_diff("a\nb\nc", "a\nB\nc")  # small documents keep the exact algorithm
    assert (small["added"], small["removed"]) == (1, 1)
