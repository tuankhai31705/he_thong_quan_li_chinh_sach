"""TC-AL-11: no password, session id or CSRF token in audit `changes` or technical logs."""

import logging

import pytest
from django.test import Client

from apps.audit.models import AuditLog
from conftest import TEST_PASSWORD

pytestmark = pytest.mark.django_db


@pytest.mark.tc("TC-AL-11")
def test_auth_flows_leave_no_secrets_in_logs(caplog, admin1, emp_hr):
    caplog.set_level(logging.DEBUG)
    wrong = "Sai-Mat-Khau-Bi-Mat-777"
    new_pw = "Moi-Mat-Khau-Bi-Mat-888!"
    created_pw = "Tao-Moi-Bi-Mat-999!"

    c = Client()
    c.post("/accounts/login/", {"username": "emp_hr", "password": wrong})
    c.post("/accounts/login/", {"username": "emp_hr", "password": TEST_PASSWORD})
    session_key = c.session.session_key
    c.get("/accounts/password/")
    csrf_token = c.cookies.get("isplm_csrftoken")
    c.post(
        "/accounts/password/",
        {"old_password": TEST_PASSWORD, "new_password1": new_pw, "new_password2": new_pw},
    )
    a = Client()
    a.force_login(admin1)
    a.post(
        "/admin-panel/users/new/",
        {
            "username": "secret_test",
            "full_name": "S",
            "email": "s@example.org",
            "password1": created_pw,
            "password2": created_pw,
        },
    )
    a.post(
        f"/admin-panel/users/{emp_hr.pk}/reset-password/",
        {"password1": created_pw + "x", "password2": created_pw + "x"},
    )

    secrets_seen = [wrong, new_pw, created_pw, TEST_PASSWORD, session_key]
    if csrf_token is not None:
        secrets_seen.append(csrf_token.value)
    audit_dump = " ".join(
        str(row) for row in AuditLog.objects.values_list("changes", "failure_reason", "user_agent")
    )
    log_dump = caplog.text + " ".join(str(r.__dict__) for r in caplog.records)
    for secret in secrets_seen:
        assert secret not in audit_dump
        assert secret not in log_dump
    assert (
        AuditLog.objects.filter(
            action__in=[
                "LOGIN_FAILURE",
                "LOGIN_SUCCESS",
                "PASSWORD_CHANGED",
                "USER_CREATED",
                "PASSWORD_RESET_BY_ADMIN",
            ]
        ).count()
        == 6
    )  # +admin login
