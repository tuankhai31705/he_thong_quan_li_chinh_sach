"""Module 08: dashboard, chart API, reports, export (TC-RPT-01..09)."""

import csv
import io
import re
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.tests.triggers import bypass
from apps.distribution.models import PolicyRecipient
from apps.policies.models import Policy, PolicyVersion
from apps.reports import selectors
from apps.workflow import engine
from apps.workflow.models import ApprovalDecision

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _get(user, url):
    r = _client(user).get(url)
    return r, (r.json() if r["Content-Type"].startswith("application/json") else None)


def _reference_counts():
    """Independent computation in Python over all rows (no shared query code)."""
    today = timezone.localdate()
    policies = list(Policy.objects.all())
    versions = list(PolicyVersion.objects.all())
    return {
        "total": sum(p.status != "ARCHIVED" for p in policies),
        "effective": sum(p.status == "ACTIVE" for p in policies),
        "draft": sum(v.status in ("DRAFT", "REVISION_REQUIRED") for v in versions),
        "pending_review": sum(v.status == "PENDING_REVIEW" for v in versions),
        "pending_approval": sum(v.status == "PENDING_APPROVAL" for v in versions),
        "review_due_soon": sum(
            p.status == "ACTIVE" and today <= p.next_review_date <= today + timedelta(days=30)
            for p in policies
        ),
        "review_overdue": sum(p.status == "ACTIVE" and p.next_review_date < today for p in policies),
        "withdrawn": sum(p.status == "WITHDRAWN" for p in policies),
    }


@pytest.mark.tc("TC-RPT-01")
def test_dashboard_numbers_match_reference_and_change_with_data(world, auditor, approver1):
    today = timezone.localdate()
    Policy.objects.filter(code="POL-001").update(next_review_date=today - timedelta(days=1))
    Policy.objects.filter(code="POL-006").update(next_review_date=today + timedelta(days=30))
    r, data = _get(auditor, "/api/v1/dashboard/summary")
    assert r.status_code == 200 and data["scope"] == "ORGANIZATION"
    assert data["counts"] == _reference_counts()
    assert data["counts"]["effective"] == 2 and data["counts"]["withdrawn"] == 1
    assert data["counts"]["review_overdue"] == 1 and data["counts"]["review_due_soon"] == 1
    engine.perform_transition(
        version_id=world["p6"].pk,
        action="withdraw",
        actor=approver1,
        comment="x",
        decision_number="2/QĐ",
        decision_date=today,
        confirm_code="POL-006",
    )
    _, after = _get(auditor, "/api/v1/dashboard/summary")
    assert after["counts"] == _reference_counts() and after["counts"]["withdrawn"] == 2
    page = _client(auditor).get("/dashboard/")
    assert page.status_code == 200 and "Tổng chính sách" in page.content.decode()


@pytest.mark.tc("TC-RPT-02")
def test_scope_follows_role(world, admin, author1, author2, rev1, approver1, auditor):
    _, adm = _get(admin, "/api/v1/dashboard/summary")
    assert adm["scope"] == "ACCOUNTS" and "counts" not in adm and adm["accounts"]["total"] >= 1
    _, aut = _get(author1, "/api/v1/dashboard/summary")
    assert aut["scope"] == "OWNED" and aut["counts"]["total"] == 5  # P1..P5, not author2's P6
    assert aut["counts"]["effective"] == 1
    _, aut2 = _get(author2, "/api/v1/dashboard/summary")
    assert aut2["counts"]["total"] == 1 and aut2["counts"]["effective"] == 1
    _, rev = _get(rev1, "/api/v1/dashboard/summary")
    assert rev["scope"] == "ASSIGNED" and rev["counts"]["total"] >= 2  # P1.. assigned via reviews
    assert rev["counts"]["total"] < 6
    for user in (approver1, auditor):
        _, org = _get(user, "/api/v1/dashboard/summary")
        assert org["scope"] == "ORGANIZATION" and org["counts"]["total"] == 6
    assert _client(admin).get("/dashboard/").status_code == 200


@pytest.mark.tc("TC-RPT-09")
def test_chart_data_match_reference(world, auditor, author1, approver1):
    _, cat = _get(auditor, "/api/v1/dashboard/charts/by-category")
    assert cat["labels"] == ["Kiểm soát truy cập"]
    assert cat["series"][0] == {"name": "Đang hiệu lực", "data": [2]}
    assert cat["series"][1] == {"name": "Khác", "data": [4]}
    _, dept = _get(auditor, "/api/v1/dashboard/charts/by-department")
    assert dept["labels"] == ["Phòng Nhân sự"] and sum(s["data"][0] for s in dept["series"]) == 6
    _, ack = _get(auditor, "/api/v1/dashboard/charts/ack-rate?limit=1")
    assert len(ack["items"]) == 1
    _, ack = _get(auditor, "/api/v1/dashboard/charts/ack-rate")
    v1 = PolicyVersion.objects.get(policy__code="POL-001")
    expected_total = PolicyRecipient.objects.filter(version=v1).exclude(status="CANCELLED").count()
    item = next(i for i in ack["items"] if i["policy_code"] == "POL-001")
    assert item["recipients"] == expected_total and item["acknowledged"] == 0 and item["rate"] == 0.0
    assert ack["overall"]["recipients"] >= expected_total and ack["by_department"]
    _, act = _get(auditor, "/api/v1/dashboard/charts/activity")
    assert len(act["labels"]) == 30 and act["labels"][-1] == timezone.localdate().isoformat()
    reference = (
        AuditLog.objects.exclude(category__in=["AUTH", "ACCESS"])
        .filter(timestamp__date=timezone.localdate())
        .count()
    )
    assert act["series"][0]["data"][-1] == reference > 0
    _, own = _get(author1, "/api/v1/dashboard/charts/activity?days=7")
    assert len(own["labels"]) == 7 and sum(own["series"][0]["data"]) <= sum(act["series"][0]["data"])


@pytest.mark.tc("TC-RPT-08")
def test_parameters_outside_whitelist_are_rejected(world, auditor):
    c = _client(auditor)
    assert c.get("/api/v1/dashboard/charts/bogus").status_code == 400
    assert c.get("/api/v1/dashboard/charts/..%2Fx").status_code in (400, 404)
    assert c.get("/api/v1/dashboard/charts/activity?days=1000").status_code == 400
    assert c.get("/api/v1/dashboard/charts/activity?days=abc").status_code == 400
    assert c.get("/api/v1/dashboard/charts/activity?days=6").status_code == 400
    assert c.get("/api/v1/dashboard/charts/ack-rate?limit=0").status_code == 400
    assert c.get("/api/v1/dashboard/charts/ack-rate?limit=51").status_code == 400
    assert c.get("/reports/bogus/").status_code == 404
    assert (
        c.get("/reports/versions/?date_from=2025-01-01&date_to=2026-12-31").status_code == 400
    )  # > 366 days
    assert c.get("/reports/versions/export.csv?date_from=2025-01-01&date_to=2026-12-31").status_code == 400
    assert c.get("/reports/versions/?status=NOPE").status_code == 400
    assert c.get("/reports/evidence/?policy=abc").status_code == 400
    assert c.get("/reports/evidence/export.csv?policy=999999").status_code == 404
    assert c.get("/reports/versions/export.xml").status_code == 404


def test_chart_permissions(world, admin, rev1, hr_emp):
    assert _client(admin).get("/api/v1/dashboard/charts/by-category").status_code == 403
    assert _client(rev1).get("/api/v1/dashboard/charts/ack-rate").status_code == 403  # no view_ack_status
    assert _client(rev1).get("/api/v1/dashboard/charts/by-category").status_code == 200
    assert _client(hr_emp).get("/api/v1/dashboard/summary").status_code == 403
    assert Client().get("/api/v1/dashboard/summary").status_code == 302


@pytest.mark.tc("TC-RPT-07")
def test_employee_and_others_cannot_open_reports(world, hr_emp, author1, rev1, admin):
    for user in (hr_emp, author1, rev1, admin):
        assert _client(user).get("/reports/").status_code == 403
        assert _client(user).get("/reports/versions/export.csv").status_code == 403
    assert _client(hr_emp).get("/dashboard/").status_code == 403


@pytest.mark.tc("TC-RPT-03")
def test_versions_report_lists_everything_and_masks_invisible_titles(world, approver1, auditor, author1):
    r = _client(auditor).get("/reports/versions/")
    html = r.content.decode()
    for code in ("POL-001", "POL-002", "POL-003", "POL-004", "POL-005", "POL-006"):
        assert code in html
    v1 = PolicyVersion.objects.get(policy__code="POL-001")
    assert v1.content_hash in html and "Đang hiệu lực" in html and "Đã thu hồi" in html
    assert "Chính sách mật khẩu" in html  # auditor sees every title
    app_html = _client(approver1).get("/reports/versions/").content.decode()
    assert (
        "POL-002" in app_html and "(không có quyền xem)" in app_html
    )  # approver cannot see unrelated drafts
    filtered = _client(auditor).get("/reports/versions/?code=POL-00&status=WITHDRAWN").content.decode()
    assert "POL-005" in filtered and "POL-001" not in filtered


@pytest.mark.tc("TC-RPT-04")
def test_review_report_states(world, auditor):
    today = timezone.localdate()
    Policy.objects.filter(code="POL-001").update(next_review_date=today - timedelta(days=3))
    Policy.objects.filter(code="POL-006").update(next_review_date=today + timedelta(days=10))
    r = _client(auditor).get("/reports/reviews/")
    html = r.content.decode()
    assert "Quá hạn" in html and "Sắp đến hạn" in html and "POL-005" not in html  # withdrawn is not scheduled


@pytest.mark.tc("TC-RPT-05")
def test_evidence_report_chain_and_tamper_detection(world, auditor):
    p = Policy.objects.get(code="POL-001")
    url = f"/reports/evidence/?policy={p.pk}"
    html = _client(auditor).get(url).content.decode()
    for needle in (
        "Tạo phiên bản",
        "Quy trình: submit_review",
        "Quy trình: approve",
        "Quyết định phê duyệt",
        "Chữ ký hợp lệ",
        "Ban hành",
        "Nhật ký #",
    ):
        assert needle in html, needle
    version = PolicyVersion.objects.get(policy=p)
    assert version.content_hash in html
    bypass("approvaldecision")
    ApprovalDecision.objects.filter(approval_request__version=version).update(
        comment="đã sửa", decision="REJECTED"
    )
    assert "CHỮ KÝ KHÔNG HỢP LỆ" in _client(auditor).get(url).content.decode()


@pytest.mark.tc("TC-RPT-06")
def test_csv_and_pdf_export_with_vietnamese_and_audit(world, auditor):
    r = _client(auditor).get("/reports/versions/export.csv")
    assert r.status_code == 200 and r.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0][1] == "Tên" and any("Chính sách mật khẩu" in c for row in rows[1:] for c in row)
    assert len(rows) == 1 + PolicyVersion.objects.count()
    pdf = _client(auditor).get("/reports/reviews/export.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    events = AuditLog.objects.filter(action="REPORT_EXPORTED").order_by("sequence")
    assert [e.changes["format"] for e in events] == ["csv", "pdf"] and events[0].changes["rows"] == len(
        rows
    ) - 1


def test_csv_neutralises_formula_titles(world, auditor, author1):
    from apps.policies import services

    version = PolicyVersion.objects.get(policy__code="POL-002")
    services.save_draft(author1, version, {"title": '=HYPERLINK("http://x")'}, version.lock_version)
    r = _client(auditor).get("/reports/versions/export.csv")
    cells = [c for row in csv.reader(io.StringIO(r.content.decode("utf-8-sig"))) for c in row]
    assert '\'=HYPERLINK("http://x")' in cells and not any(c.startswith("=") for c in cells)


def test_summary_selector_without_scope(hr_emp):
    assert selectors.scope_of(hr_emp) is None


def test_dashboard_bars_show_effective_over_total(world, auditor):
    """QA-01: each bar must match its label ("x hiệu lực / y"): value = effective, max = total."""
    html = _client(auditor).get("/dashboard/").content.decode()
    pattern = r'<progress class="w-100" value="(\d+)" max="(\d+)" aria-label="[^"]*hiệu lực trên'
    shown = sorted((int(v), int(m)) for v, m in re.findall(pattern, html))
    expected = []
    for chart in (selectors.by_category(auditor), selectors.by_department(auditor)):
        eff, other = (s["data"] for s in chart["series"])
        expected += [(e, max(e + o, 1)) for e, o in zip(eff, other, strict=True)]
    assert shown and shown == sorted(expected)
    assert all(v <= m for v, m in shown)
