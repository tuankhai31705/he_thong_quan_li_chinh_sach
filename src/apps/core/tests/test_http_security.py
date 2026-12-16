import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError
from django.test import Client

from apps.audit.models import AuditLog, Category, Result
from apps.core.settings_checks import validate_production_settings

pytestmark = pytest.mark.django_db

SRC = Path(__file__).resolve().parents[3]


@pytest.mark.tc("TC-NFR-08")
def test_healthz_ok(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200 and resp.json() == {"status": "ok"}


@pytest.mark.tc("TC-NFR-08")
def test_healthz_reports_unavailable_without_details(client):
    with mock.patch("apps.core.views.connection.cursor", side_effect=DatabaseError("secret detail")):
        resp = client.get("/healthz")
    assert resp.status_code == 503
    assert resp.json() == {"status": "unavailable"}


@pytest.mark.tc("TC-NFR-03")
def test_security_headers_present(client):
    resp = client.get("/healthz")
    csp = resp["Content-Security-Policy"]
    for directive in (
        "default-src 'self'",
        "script-src 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
    ):
        assert directive in csp
    assert resp["X-Frame-Options"] == "DENY"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert resp["Referrer-Policy"] == "same-origin"
    assert resp["Cross-Origin-Opener-Policy"] == "same-origin"
    assert "camera=()" in resp["Permissions-Policy"]
    assert len(resp["X-Request-ID"]) == 36


def test_request_id_is_server_generated(client):
    resp = client.get("/healthz", HTTP_X_REQUEST_ID="attacker-chosen")
    assert resp["X-Request-ID"] != "attacker-chosen"


@pytest.mark.urls("apps.core.tests.urls")
@pytest.mark.tc("TC-UA-19")
def test_403_is_audited():
    resp = Client().get("/t/forbidden", REMOTE_ADDR="10.9.9.9")
    assert resp.status_code == 403
    entry = AuditLog.objects.get(action="ACCESS_DENIED")
    assert entry.category == Category.ACCESS and entry.result == Result.DENIED
    assert entry.ip_address == "10.9.9.9" and entry.changes["path"] == "/t/forbidden"
    assert entry.failure_reason == "PERMISSION_DENIED"
    assert str(entry.request_id) == resp["X-Request-ID"]


@pytest.mark.urls("apps.core.tests.urls")
def test_csrf_failure_returns_403_and_is_audited():
    resp = Client(enforce_csrf_checks=True).post("/t/post", {"a": "1"})
    assert resp.status_code == 403
    assert AuditLog.objects.get(action="ACCESS_DENIED").failure_reason == "CSRF_FAILURE"


@pytest.mark.urls("apps.core.tests.urls")
def test_404_page_does_not_leak(client):
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404
    assert "Không tìm thấy" in resp.content.decode()


@pytest.mark.urls("apps.core.tests.urls")
def test_500_page_hides_details_and_shows_request_id():
    resp = Client(raise_request_exception=False).get("/t/boom")
    body = resp.content.decode()
    assert resp.status_code == 500
    assert "test failure" not in body and "Traceback" not in body
    assert resp["X-Request-ID"] in body


def test_admin_site_not_mounted_by_default(client):
    assert client.get("/django-admin/").status_code == 404


GOOD = "a" * 60


@pytest.mark.parametrize(
    "kwargs",
    [
        {"debug": True},
        {"demo_enabled": True},  # review finding R-03
        {"allowed_hosts": []},
        {"allowed_hosts": ["*"]},
        {
            "secrets_by_name": {
                "DJANGO_SECRET_KEY": "short",
                "AUDIT_HMAC_KEY": "b" * 60,
                "APPROVAL_HMAC_KEY": "c" * 60,
            }
        },
        {
            "secrets_by_name": {
                "DJANGO_SECRET_KEY": "change-me" + "x" * 60,
                "AUDIT_HMAC_KEY": "b" * 60,
                "APPROVAL_HMAC_KEY": "c" * 60,
            }
        },
        {
            "secrets_by_name": {
                "DJANGO_SECRET_KEY": GOOD,
                "AUDIT_HMAC_KEY": GOOD,
                "APPROVAL_HMAC_KEY": "c" * 60,
            }
        },
    ],
)
def test_production_guard_rejects_unsafe_config(kwargs):
    base = {
        "debug": False,
        "allowed_hosts": ["isplm.example.org"],
        "secrets_by_name": {
            "DJANGO_SECRET_KEY": GOOD,
            "AUDIT_HMAC_KEY": "b" * 60,
            "APPROVAL_HMAC_KEY": "c" * 60,
        },
    }
    with pytest.raises(ImproperlyConfigured):
        validate_production_settings(**{**base, **kwargs})


@pytest.mark.tc("TC-NFR-03")
def test_check_deploy_has_no_warnings_with_prod_settings(tmp_path):
    env = {
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "DJANGO_SECRET_KEY": "k" * 30 + "Q9x!" * 10,
        "AUDIT_HMAC_KEY": "a" * 64,
        "APPROVAL_HMAC_KEY": "b" * 64,
        "ALLOWED_HOSTS": "isplm.example.org",
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'deploy.sqlite3').as_posix()}",
        "DEBUG": "false",
        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
        "PATH": __import__("os").environ.get("PATH", ""),
    }
    proc = subprocess.run(  # noqa: S603 - fixed argv, test only
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=SRC,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_nul_byte_in_query_or_path_gets_400_not_500(client):
    """Review finding R-04: `?q=%00` made PostgreSQL raise and the user list answered 500."""
    for url in ("/accounts/login/?next=%00", "/policies/?q=%00x", "/admin-panel/users/?q=a%00b"):
        r = client.get(url)
        assert r.status_code == 400, url
