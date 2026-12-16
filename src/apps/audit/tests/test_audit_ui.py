"""Module 07 UI: search, export, verification, completeness (TC-AL-04..06, 08..10 via UI, 12..14)."""

import csv
import io
from datetime import timedelta

import pytest
from django.test import Client
from django.urls import get_resolver
from django.utils import timezone

from apps.audit.models import AuditLog, Category, Result
from apps.audit.services import export_checkpoint, record_event
from apps.core.request_meta import RequestMeta
from apps.workflow import engine
from apps.workflow.models import WorkflowTransition

from .helpers import audit_triggers_disabled

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


@pytest.fixture
def auditor(make_user):
    return make_user("aud1", "Auditor")


@pytest.fixture
def admin(make_user):
    return make_user("adm1", "Administrator")


def _event(**kw):
    kw.setdefault("category", Category.POLICY)
    kw.setdefault("action", "X_DONE")
    return record_event(**kw)


@pytest.mark.tc("TC-AL-12")
def test_filters_match_reference_query(auditor, author1, author2):
    _event(actor=author1, action="LOGIN_SUCCESS", category=Category.AUTH)
    _event(actor=author1, action="VERSION_UPDATED", resource_type="policy_version", resource_id=7)
    _event(
        actor=author2,
        action="VERSION_UPDATED",
        result=Result.DENIED,
        resource_type="policy_version",
        resource_id=8,
    )
    c = _client(auditor)

    def seqs(**params):
        r = c.get("/audit/", params)
        assert r.status_code == 200
        return {e.sequence for e in r.context["page"]}

    def expected(**flt):
        return set(AuditLog.objects.filter(**flt).values_list("sequence", flat=True))

    assert seqs(actor="author2") == expected(actor_username="author2")
    assert seqs(action="VERSION_UPDATED") == expected(action="VERSION_UPDATED")
    assert seqs(result="DENIED") == expected(result="DENIED")
    assert seqs(category="AUTH") == expected(category="AUTH")
    assert seqs(resource_type="policy_version", resource_id="7") == expected(
        resource_type="policy_version", resource_id="7"
    )
    today = timezone.localdate().isoformat()
    assert seqs(date_from=today, date_to=today) == expected()
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    assert seqs(date_from=tomorrow) == set()
    assert (
        c.get("/audit/", {"date_from": tomorrow, "date_to": today}).context["page"].paginator.count == 0
    )  # invalid range


@pytest.mark.tc("TC-AL-13")
def test_csv_export_neutralises_formulas_and_is_audited(auditor):
    _event(actor=auditor, action='=HYPERLINK("http://x")', resource_type="+cmd", resource_id="@sum")
    r = _client(auditor).get("/audit/export/?format=csv")
    assert (
        r.status_code == 200
        and r["Content-Type"].startswith("text/csv")
        and "attachment" in r["Content-Disposition"]
    )
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    cells = [cell for row in rows[1:] for cell in row]
    assert '\'=HYPERLINK("http://x")' in cells and "'+cmd" in cells and "'@sum" in cells
    assert not any(c.startswith(("=", "+", "@")) for c in cells)
    exported = AuditLog.objects.get(action="AUDIT_EXPORTED")
    assert (
        exported.actor_username == "aud1"
        and exported.changes["format"] == "csv"
        and exported.changes["rows"] >= 1
    )


def test_pdf_export(auditor):
    _event(actor=auditor, action="PDF_TEST")
    r = _client(auditor).get("/audit/export/?format=pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r["Content-Type"] == "application/pdf"
    assert AuditLog.objects.filter(action="AUDIT_EXPORTED", changes__format="pdf").exists()
    assert _client(auditor).get("/audit/export/?format=xml").status_code == 404


@pytest.mark.tc("TC-AL-14")
def test_administrator_sees_only_security_log_and_cannot_export(admin, author1, auditor):
    _event(actor=author1, action="LOGIN_SUCCESS", category=Category.AUTH)
    _event(actor=author1, action="DENIED_ACCESS", category=Category.ACCESS, result=Result.DENIED)
    _event(actor=author1, action="VERSION_UPDATED", category=Category.POLICY)
    c = _client(admin)
    page = c.get("/audit/")
    assert page.status_code == 200
    assert {e.category for e in page.context["page"]} <= {"AUTH", "ACCESS"} and page.context[
        "page"
    ].paginator.count >= 2
    assert c.get("/audit/", {"category": "POLICY"}).context["page"].paginator.count == 0
    policy_entry = AuditLog.objects.filter(category="POLICY").first()
    assert c.get(f"/audit/{policy_entry.pk}/").status_code == 404
    assert AuditLog.objects.filter(action="ACCESS_DENIED", resource_type="audit_log").exists()
    auth_entry = AuditLog.objects.filter(category="AUTH").first()
    assert c.get(f"/audit/{auth_entry.pk}/").status_code == 200
    assert c.get("/audit/export/?format=csv").status_code == 403
    assert c.get("/audit/verify/").status_code == 403
    assert c.post("/audit/verify/").status_code == 403


def test_others_get_403(author1, hr_emp):
    for user in (author1, hr_emp):
        assert _client(user).get("/audit/").status_code == 403
    assert Client().get("/audit/").status_code == 302


@pytest.mark.tc("TC-AL-06")
def test_no_route_can_modify_the_log():
    names = []

    def walk(patterns, prefix=""):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                walk(p.url_patterns, prefix + str(p.pattern))
            else:
                names.append(prefix + str(p.pattern))

    walk(get_resolver().url_patterns)
    audit_routes = [n for n in names if n.startswith("audit/")]
    assert sorted(audit_routes) == ["audit/", "audit/<int:pk>/", "audit/export/", "audit/verify/"]
    c = Client()
    entry = AuditLog.objects.first() or _event(action="X")
    for method in ("post", "put", "patch", "delete"):
        r = getattr(c, method)(f"/audit/{entry.pk}/")
        assert r.status_code in (302, 403, 405)


@pytest.mark.tc("TC-AL-08")
def test_verify_page_clean_chain(auditor):
    for i in range(30):
        _event(action=f"E{i}")
    c = _client(auditor)
    assert c.get("/audit/verify/").status_code == 200
    r = c.post("/audit/verify/")
    assert r.status_code == 200 and "Chuỗi toàn vẹn" in r.content.decode()
    ev = AuditLog.objects.filter(action="AUDIT_CHAIN_VERIFIED").order_by("-sequence").first()
    assert ev.result == "SUCCESS" and ev.actor_username == "aud1" and ev.changes["problems"] == 0


@pytest.mark.tc("TC-AL-09")
def test_verify_page_reports_tampering_position(auditor, tmp_path, settings):
    settings.AUDIT_CHECKPOINT_DIR = tmp_path
    entries = [_event(action=f"E{i}") for i in range(10)]
    target = entries[4]
    with audit_triggers_disabled() as cursor:
        cursor.execute("UPDATE audit_auditlog SET action = 'TAMPERED' WHERE sequence = %s", [target.sequence])
    r = _client(auditor).post("/audit/verify/")
    html = r.content.decode()
    assert "sai lệch" in html and f"STT {target.sequence}" in html and "ENTRY_HASH_MISMATCH" in html
    assert AuditLog.objects.filter(action="AUDIT_CHAIN_VERIFIED", result="FAILURE").exists()


@pytest.mark.tc("TC-AL-10")
def test_verify_page_detects_tail_deletion_with_checkpoint(auditor, tmp_path, settings):
    settings.AUDIT_CHECKPOINT_DIR = tmp_path
    entries = [_event(action=f"E{i}") for i in range(10)]
    export_checkpoint()
    last = AuditLog.objects.order_by("-sequence").first().sequence
    with audit_triggers_disabled() as cursor:
        cursor.execute("DELETE FROM audit_auditlog WHERE sequence >= %s", [entries[-1].sequence])
    html = _client(auditor).post("/audit/verify/").content.decode()
    # a new event may already have reused the deleted sequence number: then the hash differs
    assert ("CHECKPOINT_MISSING" in html or "CHECKPOINT_MISMATCH" in html) and f"STT {last}" in html


@pytest.mark.tc("TC-AL-04")
def test_workflow_flow_is_fully_audited_and_consistent(make_policy, author1, rev1, approver1):
    from django.utils import timezone as tz

    version = make_policy()
    engine.perform_transition(version_id=version.pk, action="submit_review", actor=author1, reviewers=[rev1])
    engine.perform_transition(version_id=version.pk, action="complete_review", actor=rev1)
    engine.perform_transition(
        version_id=version.pk, action="submit_approval", actor=author1, approver=approver1
    )
    engine.perform_transition(version_id=version.pk, action="approve", actor=approver1)
    engine.perform_transition(
        version_id=version.pk,
        action="publish",
        actor=approver1,
        effective_date=tz.localdate(),
        targets=[{"type": "ALL"}],
    )
    engine.perform_transition(
        version_id=version.pk,
        action="withdraw",
        actor=approver1,
        comment="hết hạn",
        decision_number="1/QĐ",
        decision_date=tz.localdate(),
        confirm_code=version.policy.code,
    )
    engine.perform_transition(version_id=version.pk, action="archive", actor=approver1)
    expected = {
        "POLICY_CREATED": author1,
        "REVIEW_SUBMITTED": author1,
        "REVIEW_COMPLETED": rev1,
        "APPROVAL_SUBMITTED": author1,
        "VERSION_APPROVED": approver1,
        "VERSION_PUBLISHED": approver1,
        "VERSION_EFFECTIVE": None,
        "POLICY_WITHDRAWN": approver1,
        "VERSION_ARCHIVED": approver1,
    }
    for action, actor in expected.items():
        entries = AuditLog.objects.filter(action=action, policy_version_id=version.pk, result="SUCCESS")
        assert entries.count() == 1, action
        if actor is not None:
            assert entries.get().actor_username == actor.username, action


@pytest.mark.tc("TC-AL-05")
def test_workflow_transitions_match_audit_entries(make_policy, author1, rev1, approver1):
    version = make_policy()
    engine.perform_transition(version_id=version.pk, action="submit_review", actor=author1, reviewers=[rev1])
    engine.perform_transition(version_id=version.pk, action="complete_review", actor=rev1)
    engine.perform_transition(
        version_id=version.pk, action="submit_approval", actor=author1, approver=approver1
    )
    engine.perform_transition(version_id=version.pk, action="approve", actor=approver1)
    for t in WorkflowTransition.objects.filter(version=version).exclude(from_status=""):
        match = AuditLog.objects.filter(
            policy_version_id=version.pk,
            before_state=t.from_status,
            after_state=t.to_status,
            actor_username=t.actor.username,
        )
        assert match.count() == 1, t.action
        assert abs((match.get().timestamp - t.occurred_at).total_seconds()) <= 1


def test_filters_form_rejects_garbage_without_error(auditor):
    r = _client(auditor).get(
        "/audit/", {"policy_version": "abc", "date_from": "2026-99-99", "category": "NOPE"}
    )
    assert r.status_code == 200 and r.context["page"].paginator.count == 0
    assert RequestMeta  # imported for symmetry with other tests
