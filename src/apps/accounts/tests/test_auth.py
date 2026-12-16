"""Authentication and session control (TEST_CASES §3.3.1)."""

from datetime import timedelta

import pytest
from axes.models import AccessAttempt
from django.contrib.sessions.models import Session
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services
from apps.audit.models import AuditLog
from conftest import TEST_PASSWORD

pytestmark = pytest.mark.django_db

LOGIN = "/accounts/login/"
GENERIC = "Tên đăng nhập hoặc mật khẩu không đúng"


def _post_login(client, username, password):
    return client.post(LOGIN, {"username": username, "password": password}, REMOTE_ADDR="10.0.0.5")


def _last(action):
    return AuditLog.objects.filter(action=action).order_by("-sequence").first()


@pytest.mark.tc("TC-UA-01")
def test_valid_login_redirects_home_and_audits(client, emp_hr):
    response = _post_login(client, "emp_hr", TEST_PASSWORD)
    assert response.status_code == 302
    assert response.url == "/"
    assert int(client.session["_auth_user_id"]) == emp_hr.pk
    entry = _last("LOGIN_SUCCESS")
    assert entry.actor_id == emp_hr.pk and entry.result == "SUCCESS"
    assert entry.ip_address == "10.0.0.5"


@pytest.mark.tc("TC-UA-02")
def test_wrong_password_generic_message_and_no_password_in_audit(client, emp_hr):
    response = _post_login(client, "emp_hr", "Sai-Mat-Khau-999")
    assert response.status_code == 200
    assert GENERIC in response.content.decode()
    entry = _last("LOGIN_FAILURE")
    assert entry.result == "FAILURE" and entry.changes == {"username": "emp_hr"}
    dump = str(AuditLog.objects.values_list("changes", "failure_reason"))
    assert "Sai-Mat-Khau-999" not in dump


@pytest.mark.tc("TC-UA-03")
def test_unknown_username_gets_identical_message(client, emp_hr):
    wrong_pw = _post_login(client, "emp_hr", "Sai-Mat-Khau-999").content.decode()
    unknown = _post_login(Client(), "nouser", "Sai-Mat-Khau-999").content.decode()
    assert GENERIC in unknown
    # Same page apart from the CSRF token.
    strip = lambda html: "\n".join(line for line in html.splitlines() if "csrfmiddlewaretoken" not in line)  # noqa: E731
    assert strip(wrong_pw) == strip(unknown.replace('value="nouser"', 'value="emp_hr"'))


@pytest.mark.tc("TC-UA-04")
def test_lockout_after_five_failures_then_cooloff(client, emp_hr):
    for _ in range(5):
        _post_login(client, "emp_hr", "Sai-Mat-Khau-999")
    response = _post_login(client, "emp_hr", TEST_PASSWORD)  # 6th attempt, correct password
    assert response.status_code == 429
    assert GENERIC in response.content.decode()
    assert "_auth_user_id" not in client.session
    locked = _last("ACCOUNT_LOCKED")
    assert locked is not None and locked.changes["mechanism"] == "AUTO_LOCKOUT"
    assert locked.resource_id == str(emp_hr.pk)

    # Simulate 15 minutes passing: age the attempt records past AXES_COOLOFF_TIME.
    AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=16))
    response = _post_login(client, "emp_hr", TEST_PASSWORD)
    assert response.status_code == 302


@pytest.mark.tc("TC-UA-04")
def test_admin_unlock_clears_auto_lockout(client, emp_hr, admin1):
    for _ in range(5):
        _post_login(client, "emp_hr", "Sai-Mat-Khau-999")
    assert _post_login(client, "emp_hr", TEST_PASSWORD).status_code == 429
    services.unlock_user(admin1, emp_hr)
    assert _post_login(client, "emp_hr", TEST_PASSWORD).status_code == 302
    assert _last("ACCOUNT_UNLOCKED").changes["auto_lockouts_cleared"] >= 1


@pytest.mark.tc("TC-UA-05")
def test_manual_lock_ends_existing_session_and_blocks_login(emp_hr, admin1):
    client_b = Client()
    assert _post_login(client_b, "emp_hr", TEST_PASSWORD).status_code == 302
    assert client_b.get("/").status_code == 200

    admin = Client()
    admin.force_login(admin1)
    response = admin.post(f"/admin-panel/users/{emp_hr.pk}/lock/", {"reason": "Nghi lộ mật khẩu"})
    assert response.status_code == 302

    response = client_b.get("/")
    assert response.status_code == 302 and response.url.startswith(LOGIN)
    again = _post_login(Client(), "emp_hr", TEST_PASSWORD)
    assert again.status_code == 200 and GENERIC in again.content.decode()
    entry = _last("ACCOUNT_LOCKED")
    assert entry.actor_id == admin1.pk and entry.changes["mechanism"] == "MANUAL"


def test_locked_user_rejected_even_if_session_row_survives(client, emp_hr):
    client.force_login(emp_hr)
    type(emp_hr).objects.filter(pk=emp_hr.pk).update(is_locked=True)  # bypass service on purpose
    response = client.get("/")
    assert response.status_code == 302 and response.url.startswith(LOGIN)


@pytest.mark.tc("TC-UA-07")
def test_password_change_validates_and_ends_other_sessions(emp_hr):
    c1, c2 = Client(), Client()
    for c in (c1, c2):
        assert _post_login(c, "emp_hr", TEST_PASSWORD).status_code == 302
    url = reverse("accounts:password_change")

    r = c1.post(
        url,
        {
            "old_password": "Sai-Cu-123456",
            "new_password1": "Moi-Rat-Manh-2026#",
            "new_password2": "Moi-Rat-Manh-2026#",
        },
    )
    assert r.status_code == 200 and r.context["form"].errors.get("old_password")
    r = c1.post(
        url, {"old_password": TEST_PASSWORD, "new_password1": "12345678", "new_password2": "12345678"}
    )
    assert r.status_code == 200 and r.context["form"].errors.get("new_password2")
    r = c1.post(
        url,
        {
            "old_password": TEST_PASSWORD,
            "new_password1": "Moi-Rat-Manh-2026#",
            "new_password2": "Moi-Rat-Manh-2026#",
        },
    )
    assert r.status_code == 302

    assert c1.get("/").status_code == 200  # current session kept
    r = c2.get("/")
    assert r.status_code == 302 and r.url.startswith(LOGIN)  # other session ended
    emp_hr.refresh_from_db()
    assert emp_hr.check_password("Moi-Rat-Manh-2026#")
    assert emp_hr.password_changed_at is not None
    entry = _last("PASSWORD_CHANGED")
    assert entry.actor_id == emp_hr.pk and entry.changes["other_logins_ended"] == 1
    assert "Moi-Rat-Manh" not in str(AuditLog.objects.values_list("changes", flat=True))


@pytest.mark.tc("TC-UA-08")
def test_must_change_password_redirects_until_changed(client, make_user):
    make_user("newbie", must_change_password=True)
    assert _post_login(client, "newbie", TEST_PASSWORD).status_code == 302
    for path in ("/", "/admin-panel/users/", "/accounts/profile/"):
        r = client.get(path)
        assert r.status_code == 302 and r.url == reverse("accounts:password_change")
    assert client.get(reverse("accounts:password_change")).status_code == 200
    client.post(
        reverse("accounts:password_change"),
        {
            "old_password": TEST_PASSWORD,
            "new_password1": "Moi-Rat-Manh-2026#",
            "new_password2": "Moi-Rat-Manh-2026#",
        },
    )
    assert client.get("/").status_code == 200


@pytest.mark.tc("TC-UA-09")
def test_expired_session_redirects_to_login(client, emp_hr, settings):
    assert _post_login(client, "emp_hr", TEST_PASSWORD).status_code == 302
    assert settings.SESSION_COOKIE_AGE == 30 * 60
    Session.objects.update(expire_date=timezone.now() - timedelta(seconds=1))  # "+31 minutes"
    r = client.get("/")
    assert r.status_code == 302 and r.url.startswith(LOGIN)


@pytest.mark.tc("TC-UA-09")
def test_session_cookie_attributes(client, emp_hr):
    r = _post_login(client, "emp_hr", TEST_PASSWORD)
    cookie = r.cookies["isplm_sessionid"]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"


@pytest.mark.tc("TC-UA-10")
def test_session_key_rotates_on_login(client, emp_hr):
    client.get(LOGIN)
    session = client.session
    session["probe"] = 1
    session.save()
    before = session.session_key
    _post_login(client, "emp_hr", TEST_PASSWORD)
    assert client.session.session_key != before


@pytest.mark.tc("TC-UA-20")
def test_logout_is_post_only(client, emp_hr):
    client.force_login(emp_hr)
    r = client.get("/accounts/logout/")
    assert r.status_code == 405
    assert "_auth_user_id" in client.session
    r = client.post("/accounts/logout/")
    assert r.status_code == 302
    assert "_auth_user_id" not in client.session
    assert _last("LOGOUT").actor_id == emp_hr.pk


def test_inactive_and_system_accounts_cannot_log_in(client, make_user):
    make_user("gone", is_active=False)
    r = _post_login(client, "gone", TEST_PASSWORD)
    assert r.status_code == 200 and GENERIC in r.content.decode()
    r = _post_login(client, "system", "anything-at-all")
    assert r.status_code == 200 and GENERIC in r.content.decode()


def test_login_page_redirects_open_redirect_attempt(client, emp_hr):
    r = client.post(
        LOGIN + "?next=https://evil.example/",
        {"username": "emp_hr", "password": TEST_PASSWORD, "next": "https://evil.example/"},
    )
    assert r.status_code == 302 and r.url == "/"
