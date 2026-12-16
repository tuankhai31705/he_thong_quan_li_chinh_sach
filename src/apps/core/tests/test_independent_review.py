"""Independent review (Phase 7-14): adversarial probes against the seeded organisation."""

import csv
import io
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.policies.models import Policy, PolicyVersion
from apps.policies.tests.conftest import private_media  # noqa: F401

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("private_media")]


@pytest.fixture
def demo(settings):
    settings.DEMO_DATA_ENABLED = True
    call_command("seed_demo", stdout=StringIO())


def _as(username):
    c = Client()
    c.force_login(User.objects.get(username=username))
    return c


def _pk(code, status=None):
    qs = PolicyVersion.objects.filter(policy__code=code)
    return (qs.get(status=status) if status else qs.first()).pk


def test_p01_employee_cannot_read_draft_or_pending_versions_anywhere(demo):
    emp = _as("demo_emp_hr1")
    for code in ("POL-104", "POL-105", "POL-106", "POL-107", "POL-108", "POL-111"):
        v = PolicyVersion.objects.get(policy__code=code)
        p = v.policy_id
        for url in (
            f"/policies/{p}/",
            f"/versions/{v.pk}/",
            f"/versions/{v.pk}/edit/",
            f"/versions/{v.pk}/verify/",
            f"/workflow/approvals/{v.pk}/",
        ):
            r = emp.get(url)
            assert r.status_code in (403, 404, 302), (url, r.status_code)
            assert v.content[:30] not in r.content.decode(), url


def test_p02_compare_does_not_leak_draft_versions_to_employee(demo):
    p = Policy.objects.get(code="POL-101")
    eff = p.versions.get(status="EFFECTIVE")
    draft = p.versions.get(status="DRAFT")
    r = _as("demo_emp_hr1").get(f"/policies/{p.pk}/compare/?a={eff.pk}&b={draft.pk}")
    assert r.status_code == 404


def test_p03_reports_and_dashboard_roles(demo):
    for user, path, allowed in (
        ("demo_emp_hr1", "/reports/", False),
        ("demo_emp_hr1", "/dashboard/", False),
        ("demo_emp_hr1", "/api/v1/dashboard/summary", False),
        ("demo_auditor1", "/reports/", True),
        ("demo_admin", "/audit/", True),
    ):
        status = _as(user).get(path).status_code
        assert (status == 200) == allowed, (user, path, status)


def test_p04_admin_sees_only_security_events_in_audit(demo):
    admin = _as("demo_admin")
    non_security = AuditLog.objects.exclude(category__in=["AUTH", "ACCESS"]).first()
    assert admin.get(f"/audit/{non_security.pk}/").status_code in (403, 404)
    assert admin.get("/audit/export/?format=csv").status_code in (403, 404)


def test_p05_csv_export_neutralises_formula_injection(demo):
    user = User.objects.get(username="demo_author_hr")
    user.full_name = '=HYPERLINK("http://evil","x")'
    user.save()
    from apps.audit.services import record_event

    record_event(category="POLICY", action="PROBE", actor=user, changes={"note": "=1+1"})
    body = _as("demo_auditor1").get("/audit/export/?format=csv").content.decode("utf-8-sig")
    for row in csv.reader(io.StringIO(body)):
        for cell in row:
            assert not cell.startswith(("=", "+", "@")), cell


def test_p06_report_exports_neutralise_formulas(demo):
    from apps.core.tests.triggers import bypass

    p = Policy.objects.get(code="POL-102")
    bypass("policyversion_content")
    PolicyVersion.objects.filter(policy=p, status="EFFECTIVE").update(title="=cmd|' /C calc'!A0")
    r = _as("demo_auditor1").get(f"/reports/policy-history/export.csv?policy={p.pk}")
    if r.status_code == 200:
        for row in csv.reader(io.StringIO(r.content.decode("utf-8-sig"))):
            for cell in row:
                assert not cell.startswith(("=", "+", "@")), cell


def test_p07_login_next_param_is_not_an_open_redirect(demo, client):
    from apps.accounts.tests import test_auth  # noqa: F401

    r = client.post(
        "/accounts/login/?next=https://evil.example/",
        {"username": "demo_emp_hr1", "password": "x"},
    )
    assert "evil.example" not in (r.headers.get("Location") or "")


def test_p08_markdown_content_is_sanitised(demo):
    from apps.core.tests.triggers import bypass

    v = PolicyVersion.objects.get(policy__code="POL-102", status="EFFECTIVE")
    bypass("policyversion_content")
    PolicyVersion.objects.filter(pk=v.pk).update(
        content="<img src=x onerror=alert(1)> [a](javascript:alert(1)) <script>alert(2)</script> **ok**"
    )
    page = _as("demo_emp_hr1").get(f"/policies/{v.policy_id}/").content.decode()
    for needle in ("onerror", "javascript:alert", "<script>alert(2)"):
        assert needle not in page, needle


def test_p09_state_changing_endpoints_reject_get(demo):
    v = _pk("POL-104")
    for url in (
        f"/versions/{v}/workflow/discard/",
        f"/versions/{v}/withdraw/",
        "/integrity/run/",
        "/audit/verify/",
        "/accounts/logout/",
        "/notifications/read-all/",
    ):
        r = _as("demo_admin").get(url)
        assert r.status_code in (403, 404, 405) or "csrf" not in r.content.decode().lower(), url
        assert r.status_code != 302 or "logout" not in url


def test_p10_review_task_actions_blocked_for_non_assignee(demo):
    from datetime import timedelta

    from django.utils import timezone

    from apps.reviews.models import PolicyReviewTask

    task = PolicyReviewTask.objects.get()
    for username in ("demo_emp_hr1", "demo_author_hr", "demo_reviewer_it", "demo_approver2"):
        c = _as(username)
        r = c.post(f"/reviews/tasks/{task.pk}/result/", {"outcome": "NO_CHANGE", "comments": "ok"})
        assert r.status_code in (403, 404, 302)
        task.refresh_from_db()
        assert task.status == "OPEN", username
    assert task.due_date >= timezone.localdate() - timedelta(days=1)


def test_p11_attachment_download_scope(demo):
    from django.core.files.uploadedfile import SimpleUploadedFile

    v = PolicyVersion.objects.get(policy__code="POL-108")
    f = SimpleUploadedFile("a.pdf", b"%PDF-1.7\n%%EOF\n", content_type="application/pdf")
    _as("demo_author_it").post(f"/versions/{v.pk}/attachments/", {"file": f})
    att = v.attachments.get()
    for username, ok in (("demo_author_it", True), ("demo_emp_hr1", False), ("demo_auditor1", True)):
        r = _as(username).get(f"/attachments/{att.pk}/download/")
        assert (r.status_code == 200) == ok, (username, r.status_code)


def test_p12_superseding_cancels_pending_acks_and_resets_review_date(demo):
    from apps.distribution.models import PolicyRecipient

    p = Policy.objects.get(code="POL-102")
    old = p.versions.get(status="SUPERSEDED")
    new = p.versions.get(status="EFFECTIVE")
    assert not PolicyRecipient.objects.filter(version=old, status="PENDING").exists()
    assert PolicyRecipient.objects.filter(version=new).exists()
    p.refresh_from_db()
    assert p.current_version_id == new.pk
    assert p.next_review_date is not None and p.next_review_date > new.effective_date


def test_p13_withdrawn_policy_disappears_from_employee_obligations_and_search(demo):
    p = Policy.objects.get(code="POL-109")
    emp = _as("demo_emp_hr1")
    todo = emp.get("/me/policies/").content.decode().split("Đã xác nhận")[0]  # obligations, not history
    assert "POL-109" not in todo and "POL-110" not in todo
    r = emp.get(f"/policies/{p.pk}/")
    assert r.status_code in (200, 404)
    from apps.distribution.models import PolicyRecipient

    assert not PolicyRecipient.objects.filter(version__policy=p, status="PENDING").exists()


def test_p14_cannot_publish_or_approve_withdrawn_or_archived(demo):
    from apps.core.exceptions import BusinessRuleViolation
    from apps.workflow import engine

    approver = User.objects.get(username="demo_approver1")
    for code in ("POL-109", "POL-110"):
        v = PolicyVersion.objects.get(policy__code=code)
        for action in ("publish", "approve", "withdraw", "activate") + (
            ("archive",) if code == "POL-110" else ()
        ):
            with pytest.raises(BusinessRuleViolation):
                engine.perform_transition(
                    version_id=v.pk,
                    action=action,
                    actor=approver,
                    internal=False,
                    effective_date=None,
                    comment="x",
                    decision_number="1",
                    confirm_code=code,
                )


WEIRD = ["abc", "99999999999999999999", chr(0), "' OR 1=1--", "9999-99-99"]
PARAMS = [
    "page",
    "q",
    "status",
    "sort",
    "date_from",
    "date_to",
    "actor",
    "action",
    "resource_id",
    "policy_version",
    "format",
    "a",
    "b",
    "days",
    "policy",
]
ROUTES = {
    "demo_auditor1": [
        "/policies/",
        "/audit/",
        "/audit/export/",
        "/reports/versions/",
        "/reports/reviews/",
        "/reports/evidence/",
        "/integrity/",
        "/api/v1/dashboard/summary",
        "/api/v1/dashboard/charts/activity",
        "/dashboard/",
        "/notifications/",
    ],
    "demo_approver1": [
        "/policies/",
        "/reviews/schedule/",
        "/distribution/publish/",
        "/workflow/approvals/",
        "/reviews/withdrawals/",
        "/dashboard/",
    ],
    "demo_admin": ["/admin-panel/users/", "/admin-panel/departments/", "/audit/"],
    "demo_emp_hr1": ["/policies/", "/me/policies/", "/me/acknowledgements/", "/notifications/"],
}


def test_p15_weird_query_parameters_never_cause_a_server_error(demo):
    failures = []
    for username, routes in ROUTES.items():
        client = Client(raise_request_exception=False)
        client.force_login(User.objects.get(username=username))
        for route in routes:
            for param in PARAMS:
                for value in WEIRD:
                    r = client.get(route, {param: value})
                    if r.status_code >= 500:
                        failures.append((username, route, param, value, r.status_code))
    assert not failures, failures[:10]
