"""Workflow Engine + Module 03: TC-WF-05..23, SoD (TC-AL-02), signatures, XSS in comments."""

import pytest
from django.test import Client

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.tests.triggers import bypass
from apps.notifications.models import Notification
from apps.policies import services
from apps.policies.models import PolicyVersion
from apps.workflow import engine
from apps.workflow.models import ApprovalDecision, ApprovalRequest, ReviewAssignment, WorkflowTransition

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _v(version):
    return PolicyVersion.objects.get(pk=version.pk)


def _do(version, action, actor, **payload):
    return engine.perform_transition(version_id=version.pk, action=action, actor=actor, **payload)


def _code(version, action, actor, **payload):
    with pytest.raises(BusinessRuleViolation) as exc:
        _do(version, action, actor, **payload)
    return exc.value.code


@pytest.fixture
def rev1(make_user, dept_hr):
    return make_user("rev1", "Policy Reviewer", department=dept_hr)


@pytest.fixture
def rev2(make_user, dept_hr):
    return make_user("rev2", "Policy Reviewer", department=dept_hr)


@pytest.fixture
def version(make_policy):
    return make_policy()


@pytest.fixture
def reviewed(version, author1, rev1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    _do(version, "complete_review", rev1)
    return _v(version)


@pytest.fixture
def pending_approval(reviewed, author1, approver1):
    _do(reviewed, "submit_approval", author1, approver=approver1)
    return _v(reviewed)


# ------------------------------------------------------------------ review


@pytest.mark.tc("TC-WF-05")
def test_submit_review_creates_request_notifies_and_audits(version, author1, rev1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    v = _v(version)
    assert v.status == "PENDING_REVIEW"
    assignment = ReviewAssignment.objects.get(reviewer=rev1)
    assert assignment.review_request.submitted_hash == v.content_hash
    assert Notification.objects.filter(recipient=rev1, kind="REVIEW_REQUESTED").count() == 1
    assert AuditLog.objects.filter(action="REVIEW_SUBMITTED").exists()
    assert WorkflowTransition.objects.filter(version=version, action="submit_review").exists()


@pytest.mark.tc("TC-WF-06")
def test_author_cannot_be_reviewer(version, author1, author2):
    assert _code(version, "submit_review", author1, reviewers=[author1]) in (
        ErrorCode.SOD_VIOLATION,
        ErrorCode.VALIDATION_ERROR,
    )
    assert _v(version).status == "DRAFT"
    assert not ReviewAssignment.objects.exists()


@pytest.mark.tc("TC-WF-06")
def test_contributor_cannot_be_reviewer(version, author1, make_user, dept_hr):
    reviewer_author = make_user("revauth", "Policy Reviewer", department=dept_hr)
    from apps.policies.services import _add_contributor

    _add_contributor(version, reviewer_author)
    assert _code(version, "submit_review", author1, reviewers=[reviewer_author]) == ErrorCode.SOD_VIOLATION


@pytest.mark.tc("TC-WF-07")
def test_content_locked_while_pending_review(version, author1, rev1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    v = _v(version)
    with pytest.raises(BusinessRuleViolation):
        services.save_draft(
            author1,
            v,
            {"title": "x", "purpose": "p", "scope_text": "s", "content": "c", "classification": "INTERNAL"},
            v.lock_version,
        )
    from django.db import DatabaseError

    with pytest.raises(DatabaseError):  # DB trigger is the second line of defence
        PolicyVersion.objects.filter(pk=v.pk).update(content="tampered")


@pytest.mark.tc("TC-WF-08")
def test_request_revision_needs_reason_then_returns_to_author(version, author1, rev1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    assert _code(version, "request_revision", rev1, comment="  ") == ErrorCode.VALIDATION_ERROR
    assert _v(version).status == "PENDING_REVIEW"
    _do(version, "request_revision", rev1, comment="Thiếu phạm vi", section_ref="Mục 2")
    assert _v(version).status == "REVISION_REQUIRED"
    assert Notification.objects.filter(recipient=author1, kind="REVIEW_CHANGES_REQUESTED").exists()
    # the author may edit again and resubmit (round 2)
    v = _v(version)
    services.save_draft(
        author1,
        v,
        {
            "title": v.title,
            "purpose": v.purpose,
            "scope_text": v.scope_text,
            "content": "Nội dung mới",
            "classification": "INTERNAL",
        },
        v.lock_version,
    )
    _do(version, "submit_review", author1, reviewers=[rev1])
    assert ReviewAssignment.objects.filter(reviewer=rev1).count() == 2


@pytest.mark.tc("TC-WF-09")
def test_unassigned_reviewer_gets_404_and_audit(version, author1, rev1, rev2):
    _do(version, "submit_review", author1, reviewers=[rev1])
    assignment = ReviewAssignment.objects.get(reviewer=rev1)
    c = _client(rev2)
    assert c.get(f"/workflow/reviews/{assignment.pk}/").status_code == 404
    assert c.post(f"/workflow/reviews/{assignment.pk}/complete/").status_code == 404
    assert AuditLog.objects.filter(action="ACCESS_DENIED").exists()
    assert _code(version, "complete_review", rev2) == ErrorCode.PERMISSION_DENIED
    assert _v(version).status == "PENDING_REVIEW"


@pytest.mark.tc("TC-WF-10")
def test_two_reviewers_both_must_finish(version, author1, rev1, rev2):
    _do(version, "submit_review", author1, reviewers=[rev1, rev2])
    _do(version, "complete_review", rev1)
    assert _v(version).status == "PENDING_REVIEW"
    assert _code(version, "complete_review", rev1) in (
        ErrorCode.ALREADY_PROCESSED,
        ErrorCode.PERMISSION_DENIED,
    )
    _do(version, "complete_review", rev2)
    v = _v(version)
    assert v.status == "REVIEWED" and v.reviewed_hash == v.content_hash
    assert AuditLog.objects.filter(action="VERSION_REVIEWED").exists()


def test_recall_review_only_before_any_decision(version, author1, rev1, rev2):
    _do(version, "submit_review", author1, reviewers=[rev1, rev2])
    _do(version, "complete_review", rev1)
    assert _code(version, "recall_review", author1) == ErrorCode.CONFLICT


def test_recall_review_returns_to_draft(version, author1, rev1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    _do(version, "recall_review", author1)
    assert _v(version).status == "DRAFT"
    assert Notification.objects.filter(recipient=rev1, kind="REVIEW_RECALLED").exists()


# ------------------------------------------------------------------ approval


@pytest.mark.tc("TC-WF-11")
def test_cannot_skip_steps(version, author1, approver1):
    assert _code(version, "submit_approval", author1, approver=approver1) == ErrorCode.INVALID_TRANSITION
    assert _code(version, "approve", approver1) == ErrorCode.INVALID_TRANSITION
    assert _v(version).status == "DRAFT"


@pytest.mark.tc("TC-WF-12")
def test_reviewer_cannot_be_approver(reviewed, author1, rev1):
    assert _v(reviewed).status == "REVIEWED"
    assert _code(reviewed, "submit_approval", author1, approver=rev1) in (
        ErrorCode.SOD_VIOLATION,
        ErrorCode.VALIDATION_ERROR,
    )
    assert not ApprovalRequest.objects.exists()


@pytest.mark.tc("TC-WF-13")
def test_approve_stores_hash_and_valid_signature(pending_approval, approver1):
    _do(pending_approval, "approve", approver1, comment="OK")
    v = _v(pending_approval)
    d = ApprovalDecision.objects.get()
    assert v.status == "APPROVED" and v.approved_by_id == approver1.pk
    assert d.content_hash == v.content_hash == v.approved_hash
    assert engine.verify_decision_signature(d)
    assert AuditLog.objects.filter(action="VERSION_APPROVED").exists()


@pytest.mark.tc("TC-WF-13")
def test_tampered_signature_is_detected(pending_approval, approver1):
    _do(pending_approval, "approve", approver1)
    d = ApprovalDecision.objects.get()
    d.comment = d.comment + "x"
    d.content_hash = "0" * 64
    assert not engine.verify_decision_signature(d)


@pytest.mark.tc("TC-WF-14")
def test_reject_requires_reason(pending_approval, approver1):
    assert _code(pending_approval, "reject", approver1, comment="") == ErrorCode.VALIDATION_ERROR
    _do(pending_approval, "reject", approver1, comment="Chưa phù hợp")
    assert _v(pending_approval).status == "REJECTED"
    assert Notification.objects.filter(kind="VERSION_REJECTED").exists()


@pytest.mark.tc("TC-WF-15")
def test_self_approval_blocked_even_if_request_forged(pending_approval, author1, approver1):
    ApprovalRequest.objects.filter(version=pending_approval).update(approver=author1)
    from django.contrib.auth.models import Group

    from apps.accounts.models import User

    author1.groups.add(Group.objects.get(name="Policy Approver"))
    author1 = User.objects.get(pk=author1.pk)  # fresh permission cache
    assert _code(pending_approval, "approve", author1) == ErrorCode.SOD_VIOLATION
    assert not ApprovalDecision.objects.exists()
    assert _v(pending_approval).status == "PENDING_APPROVAL"
    assert AuditLog.objects.filter(result="DENIED", action="VERSION_APPROVED").exists()


@pytest.mark.tc("TC-WF-16")
def test_integrity_mismatch_blocks_approval(pending_approval, approver1):
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=pending_approval.pk).update(content="Nội dung bị sửa trái phép")
    assert _code(pending_approval, "approve", approver1) == ErrorCode.INTEGRITY_MISMATCH
    assert not ApprovalDecision.objects.exists()
    assert _v(pending_approval).status == "PENDING_APPROVAL"
    assert AuditLog.objects.filter(category="INTEGRITY").exists()


@pytest.mark.tc("TC-WF-17")
def test_wrong_action_for_state(version, author1, rev1):
    for action in ("complete_review", "request_revision", "approve", "reject", "reopen", "cancel_approved"):
        actor = rev1 if "review" in action or action == "request_revision" else author1
        assert _code(version, action, actor) in (ErrorCode.INVALID_TRANSITION, ErrorCode.PERMISSION_DENIED)
    assert _code(version, "no_such_action", author1) == ErrorCode.INVALID_TRANSITION
    assert _v(version).status == "DRAFT"


@pytest.mark.tc("TC-WF-18")
def test_status_field_in_post_is_ignored(version, author1):
    c = _client(author1)
    r = c.post(f"/versions/{version.pk}/edit/", {"status": "APPROVED", "title": "x"})
    assert r.status_code in (200, 302)
    assert _v(version).status == "DRAFT"


@pytest.mark.tc("TC-WF-19")
def test_double_approval_creates_single_decision(pending_approval, approver1):
    _do(pending_approval, "approve", approver1)
    assert _code(pending_approval, "approve", approver1) in (
        ErrorCode.INVALID_TRANSITION,
        ErrorCode.ALREADY_PROCESSED,
    )
    assert ApprovalDecision.objects.count() == 1


@pytest.mark.tc("TC-WF-21")
def test_reopen_after_reject_needs_full_cycle(pending_approval, author1, approver1, rev1):
    _do(pending_approval, "reject", approver1, comment="Sửa lại")
    _do(pending_approval, "reopen", author1)
    v = _v(pending_approval)
    assert v.status == "DRAFT" and v.revision == 1 and not v.reviewed_hash
    assert _code(v, "submit_approval", author1, approver=approver1) == ErrorCode.INVALID_TRANSITION
    _do(v, "submit_review", author1, reviewers=[rev1])
    assert _v(v).status == "PENDING_REVIEW"


@pytest.mark.tc("TC-WF-22")
def test_history_shows_full_chain_to_authorised_users(pending_approval, author1, approver1, rev1, hr_emp):
    _do(pending_approval, "approve", approver1)
    actions = list(
        WorkflowTransition.objects.filter(version=pending_approval).values_list("action", flat=True)
    )
    assert actions == ["create_policy", "submit_review", "complete_review", "submit_approval", "approve"]
    page = _client(author1).get(f"/versions/{pending_approval.pk}/")
    assert page.status_code == 200 and "Lịch sử quy trình" in page.content.decode()
    assert _client(hr_emp).get(f"/versions/{pending_approval.pk}/").status_code == 404


@pytest.mark.tc("TC-WF-23")
def test_notification_for_each_step(version, author1, rev1, approver1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    _do(version, "complete_review", rev1)
    _do(version, "submit_approval", author1, approver=approver1)
    _do(version, "approve", approver1)
    kinds = set(Notification.objects.values_list("kind", flat=True))
    assert {"REVIEW_REQUESTED", "REVIEW_FINISHED", "APPROVAL_REQUESTED", "VERSION_APPROVED"} <= kinds
    assert not Notification.objects.filter(
        recipient=approver1, kind="VERSION_APPROVED", is_read=True
    ).exists()


def test_notifications_are_private_to_recipient(version, author1, rev1, rev2):
    _do(version, "submit_review", author1, reviewers=[rev1])
    n = Notification.objects.get(recipient=rev1)
    _client(rev2).post(f"/notifications/{n.pk}/read/")
    n.refresh_from_db()
    assert not n.is_read
    _client(rev1).post(f"/notifications/{n.pk}/read/")
    n.refresh_from_db()
    assert n.is_read


# ------------------------------------------------------------------ others


@pytest.mark.tc("TC-AL-02")
def test_sod_aggregate_no_role_overlap_in_approved_version(pending_approval, approver1, author1, rev1):
    _do(pending_approval, "approve", approver1)
    authors = engine.author_ids(pending_approval)
    reviewers = engine.reviewer_ids(pending_approval)
    assert not (authors & reviewers) and approver1.pk not in authors | reviewers


def test_discard_and_cancel_keep_records(version, author1):
    _do(version, "discard", author1, comment="Không cần")
    assert _v(version).status == "DISCARDED"
    assert PolicyVersion.objects.filter(pk=version.pk).exists()


def test_cancel_approved_by_publisher(pending_approval, approver1):
    _do(pending_approval, "approve", approver1)
    _do(pending_approval, "cancel_approved", approver1, comment="Hủy")
    assert _v(pending_approval).status == "DISCARDED"
    assert ApprovalDecision.objects.count() == 1  # the decision record is kept


@pytest.mark.tc("TC-WF-24")
def test_review_comment_is_escaped(version, author1, rev1):
    _do(version, "submit_review", author1, reviewers=[rev1])
    a = ReviewAssignment.objects.get(reviewer=rev1)
    c = _client(rev1)
    c.post(f"/workflow/reviews/{a.pk}/comment/", {"body": "<script>alert(1)</script>", "section_ref": ""})
    html = c.get(f"/workflow/reviews/{a.pk}/").content.decode()
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_reviewer_ui_flow_via_http(version, author1, rev1):
    c = _client(author1)
    r = c.post(f"/versions/{version.pk}/workflow/submit-review/", {"reviewers": [rev1.pk]})
    assert r.status_code == 302 and _v(version).status == "PENDING_REVIEW"
    a = ReviewAssignment.objects.get(reviewer=rev1)
    cr = _client(rev1)
    assert cr.post(f"/workflow/reviews/{a.pk}/complete/").status_code == 302
    assert _v(version).status == "REVIEWED"
    assert _client(rev1).get("/workflow/reviews/").status_code == 200


def test_approver_ui_flow_via_http(reviewed, author1, approver1):
    c = _client(author1)
    c.post(f"/versions/{reviewed.pk}/workflow/submit-approval/", {"approver": approver1.pk})
    req = ApprovalRequest.objects.get()
    ca = _client(approver1)
    assert ca.get(f"/workflow/approvals/{req.pk}/").status_code == 200
    ca.post(f"/workflow/approvals/{req.pk}/approve/", {"comment": "ok"})
    assert _v(reviewed).status == "APPROVED"


def test_auditor_cannot_run_transitions(version, auditor1):
    assert _client(auditor1).post(f"/versions/{version.pk}/workflow/discard/").status_code == 403
    assert _v(version).status == "DRAFT"


@pytest.mark.tc("TC-WF-31")
def test_review_comments_are_stored_shown_to_author_and_immutable(version, author1, rev1):
    from django.db import DatabaseError

    from apps.workflow import services as wf_services
    from apps.workflow.models import ReviewComment

    _do(version, "submit_review", author1, reviewers=[rev1])
    a = ReviewAssignment.objects.get(reviewer=rev1)
    comment = wf_services.add_review_comment(rev1, a, "Cần bổ sung phạm vi", "Mục 3")
    assert comment.section_ref == "Mục 3" and comment.kind == "COMMENT"
    assert AuditLog.objects.filter(action="REVIEW_COMMENT_ADDED", result="SUCCESS").count() == 1
    with pytest.raises(BusinessRuleViolation) as exc:
        wf_services.add_review_comment(rev1, a, "x" * 4001)
    assert exc.value.code == ErrorCode.VALIDATION_ERROR
    assert ReviewComment.objects.count() == 1
    page = _client(author1).get(f"/versions/{version.pk}/").content.decode()
    assert "Cần bổ sung phạm vi" in page
    with pytest.raises(DatabaseError):
        ReviewComment.objects.filter(pk=comment.pk).update(body="đã sửa")
    with pytest.raises(DatabaseError):
        ReviewComment.objects.filter(pk=comment.pk).delete()


# ------------------------------------------------------------ negative paths (Phase 12 coverage)


def test_submit_review_validation_and_sod_branches(version, author1, author2, rev1, make_user, dept_hr):
    assert _code(version, "submit_review", author1, reviewers=[]) == ErrorCode.VALIDATION_ERROR
    assert _code(version, "submit_review", author2, reviewers=[rev1]) == ErrorCode.PERMISSION_DENIED
    assert _code(version, "submit_review", author1, reviewers=[author1]) == ErrorCode.SOD_VIOLATION
    plain = make_user("plain1", department=dept_hr)
    assert _code(version, "submit_review", author1, reviewers=[plain]) == ErrorCode.VALIDATION_ERROR
    _do(version, "submit_review", author1, reviewers=[rev1])
    assert PolicyVersion.objects.get(pk=version.pk).status == "PENDING_REVIEW"
    assert _code(version, "submit_review", author1, reviewers=[rev1]) == ErrorCode.INVALID_TRANSITION


def test_submit_review_requires_complete_content(make_policy, author1, rev1):
    v = make_policy()
    PolicyVersion.objects.filter(pk=v.pk).update(scope_text=" ")  # drafts are editable
    assert _code(v, "submit_review", author1, reviewers=[rev1]) == ErrorCode.VALIDATION_ERROR


def test_approval_request_validation_branches(reviewed, author1, rev1, approver1, make_user, dept_hr):
    assert _code(reviewed, "submit_approval", author1) == ErrorCode.VALIDATION_ERROR
    plain = make_user("plain2", department=dept_hr)
    assert _code(reviewed, "submit_approval", author1, approver=plain) == ErrorCode.VALIDATION_ERROR
    other = make_user("approver9", "Policy Approver", "Policy Reviewer", department=dept_hr)
    assert _code(reviewed, "submit_approval", author1, approver=rev1) == ErrorCode.VALIDATION_ERROR
    assert other.pk != rev1.pk
    _do(reviewed, "submit_approval", author1, approver=approver1)
    assert _code(reviewed, "approve", author1) == ErrorCode.PERMISSION_DENIED
    stranger = make_user("approver8", "Policy Approver", department=dept_hr)
    assert _code(reviewed, "approve", stranger) == ErrorCode.PERMISSION_DENIED


def test_reviewer_cannot_be_the_approver(reviewed, author1, rev1):
    from django.contrib.auth.models import Group

    rev1.groups.add(Group.objects.get(name="Policy Approver"))
    fresh = type(rev1).objects.get(pk=rev1.pk)  # drop the per-instance permission cache
    assert _code(reviewed, "submit_approval", author1, approver=fresh) == ErrorCode.SOD_VIOLATION
    assert PolicyVersion.objects.get(pk=reviewed.pk).status == "REVIEWED"


def test_reopen_reviewed_needs_reason_and_author(reviewed, author1, author2):
    assert _code(reviewed, "reopen_reviewed", author1, comment=" ") == ErrorCode.VALIDATION_ERROR
    assert _code(reviewed, "reopen_reviewed", author2, comment="x") == ErrorCode.PERMISSION_DENIED
    _do(reviewed, "reopen_reviewed", author1, comment="Bổ sung")
    assert PolicyVersion.objects.get(pk=reviewed.pk).status == "DRAFT"


def test_review_comment_service_rejects_outsiders_and_blank(version, author1, rev1, rev2):
    from apps.workflow import services as wf_services

    _do(version, "submit_review", author1, reviewers=[rev1])
    a = ReviewAssignment.objects.get(reviewer=rev1)
    with pytest.raises(BusinessRuleViolation) as blank:
        wf_services.add_review_comment(rev1, a, "   ")
    assert blank.value.code == ErrorCode.VALIDATION_ERROR
    with pytest.raises(BusinessRuleViolation) as outsider:
        wf_services.add_review_comment(rev2, a, "xin chào")
    assert outsider.value.code == ErrorCode.PERMISSION_DENIED
    _do(version, "complete_review", rev1)
    with pytest.raises(BusinessRuleViolation) as closed:
        wf_services.add_review_comment(rev1, a, "muộn")
    assert closed.value.code == ErrorCode.INVALID_TRANSITION


def test_available_actions_follow_roles(version, author1, rev1, approver1):
    names = {s.action for s in engine.available_actions(author1, version)}
    assert "submit_review" in names
    assert not {s.action for s in engine.available_actions(approver1, version)} & {"submit_review"}
    _do(version, "submit_review", author1, reviewers=[rev1])
    v = PolicyVersion.objects.get(pk=version.pk)
    assert "complete_review" in {s.action for s in engine.available_actions(rev1, v)}
    assert "complete_review" not in {s.action for s in engine.available_actions(author1, v)}


def test_reopen_reviewed_from_the_page_has_a_reason_field(reviewed, author1):
    """Browser QA BUG-01: T06b needs a reason, so the panel must offer the field."""
    c = _client(author1)
    html = c.get(f"/versions/{reviewed.pk}/").content.decode()
    form = html.split(f'action="/versions/{reviewed.pk}/workflow/reopen-reviewed/"')[1].split("</form>")[0]
    assert 'name="comment"' in form
    c.post(f"/versions/{reviewed.pk}/workflow/reopen-reviewed/", {"comment": "Bổ sung điều khoản"})
    assert _v(reviewed).status == "DRAFT"
