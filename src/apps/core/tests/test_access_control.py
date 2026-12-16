"""Deny-by-default and role × route matrix (TC-UA-16, TC-UA-19, TC-UA-21)."""

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver

from apps.accounts.models import Department, User
from apps.audit.models import AuditLog
from apps.core.permissions import access_is_declared
from apps.policies import services
from apps.policies.models import Policy, PolicyAttachment, PolicyCategory, PolicyVersion

from .rbac_expectations import EXCLUDED, EXPECTATIONS, ROLES, WRITE_ENDPOINTS

ROLE_NAMES = {
    "ADM": "Administrator",
    "AUT": "Policy Author",
    "REV": "Policy Reviewer",
    "APP": "Policy Approver",
    "EMP": "Employee",
    "AUD": "Auditor",
}


def _iter_patterns(resolver=None, namespace=""):
    resolver = resolver or get_resolver()
    for p in resolver.url_patterns:
        if isinstance(p, URLResolver):
            ns = f"{namespace}{p.namespace}:" if p.namespace else namespace
            yield from _iter_patterns(p, ns)
        elif isinstance(p, URLPattern):
            yield f"{namespace}{p.name}" if p.name else None, p.callback


def test_all_urls_declare_access():
    undeclared = [name for name, cb in _iter_patterns() if not access_is_declared(cb)]
    assert undeclared == []


def test_all_routes_have_expectations():
    names = {name for name, _ in _iter_patterns()}
    missing = names - set(EXPECTATIONS) - EXCLUDED
    assert missing == set(), f"add these routes to rbac_expectations.py: {sorted(missing)}"


@pytest.fixture
def world(make_user, settings, tmp_path):
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(tmp_path / "private")},
        },
    }
    dept = Department.objects.create(code="RBAC", name="Phòng RBAC")
    users = {code: make_user(f"rbac_{code.lower()}", ROLE_NAMES[code], department=dept) for code in ROLES}
    users["ADM2"] = make_user("rbac_adm2", "Administrator")  # keeps an admin around for actions
    target = make_user("rbac_target")
    role = Group.objects.get(name="Policy Reviewer")
    category = PolicyCategory.objects.create(code="RBAC", name="Danh mục RBAC")
    version = services.create_policy(
        users["AUT"],
        {
            "code": "POL-900",
            "category": category,
            "owner_department": dept,
            "applies_to_all": True,
            "scope_departments": [],
            "review_cycle_months": 12,
            "title": "RBAC",
            "purpose": "p",
            "scope_text": "s",
            "content": "c",
            "classification": "INTERNAL",
        },
    )
    attachment = services.add_attachment(users["AUT"], version, SimpleUploadedFile("a.pdf", b"%PDF-1.4 rbac"))
    ids = {
        "user": target.pk,
        "dept": dept.pk,
        "role": role.pk,
        "category": category.pk,
        "policy": version.policy_id,
        "version": version.pk,
        "attachment": attachment.pk,
    }
    return users, ids


@pytest.mark.django_db
@pytest.mark.tc("TC-UA-16")
def test_role_route_matrix(world):
    users, ids = world
    mismatches = []
    for name, (method, template, expected) in EXPECTATIONS.items():
        path = template.format(**ids)
        for code in ROLES:
            client = Client()
            client.force_login(users[code])
            response = client.get(path) if method == "GET" else client.post(path, {"active": "1"})
            if response.status_code != expected[code]:
                mismatches.append((name, code, method, path, response.status_code, expected[code]))
    assert mismatches == []


@pytest.mark.django_db
def test_anonymous_is_redirected_to_login_everywhere(world):
    _, ids = world
    for name, (method, template, _) in EXPECTATIONS.items():
        path = template.format(**ids)
        response = Client().get(path) if method == "GET" else Client().post(path)
        assert response.status_code == 302, name
        assert response.url.startswith("/accounts/login/"), name


@pytest.mark.django_db
@pytest.mark.tc("TC-UA-19")
def test_access_denied_is_logged_with_context(emp_hr):
    client = Client()
    client.force_login(emp_hr)
    response = client.get("/admin-panel/users/", REMOTE_ADDR="10.1.2.3")
    assert response.status_code == 403
    entry = AuditLog.objects.filter(action="ACCESS_DENIED").order_by("-sequence").first()
    assert entry.actor_id == emp_hr.pk
    assert entry.ip_address == "10.1.2.3"
    assert entry.changes["path"] == "/admin-panel/users/"
    assert str(entry.request_id) == response["X-Request-ID"]


@pytest.mark.django_db
@pytest.mark.tc("TC-UA-21")
def test_auditor_cannot_write_anything(world):
    users, ids = world
    auditor = users["AUD"]
    client = Client()
    client.force_login(auditor)
    before_users = list(User.objects.order_by("pk").values())
    before_depts = list(Department.objects.order_by("pk").values())
    before_perms = {g.pk: set(g.permissions.values_list("pk", flat=True)) for g in Group.objects.all()}
    before_roles = {u.pk: set(u.groups.values_list("pk", flat=True)) for u in User.objects.all()}
    before_policy = (
        list(Policy.objects.order_by("pk").values()),
        list(PolicyVersion.objects.order_by("pk").values()),
        list(PolicyCategory.objects.order_by("pk").values()),
        list(PolicyAttachment.objects.order_by("pk").values()),
    )
    payload = {
        "reason": "x",
        "active": "0",
        "code": "HACK",
        "name": "Hack",
        "full_name": "Hack",
        "email": "hack@example.org",
        "username": "hack",
        "password1": "Hack-Hack-2026!!",
        "password2": "Hack-Hack-2026!!",
        "roles": [],
        "permissions": [],
    }
    for template in WRITE_ENDPOINTS:
        response = client.post(template.format(**ids), payload)
        assert response.status_code in (403, 404), template
    assert list(User.objects.order_by("pk").values()) == before_users
    assert list(Department.objects.order_by("pk").values()) == before_depts
    assert {
        g.pk: set(g.permissions.values_list("pk", flat=True)) for g in Group.objects.all()
    } == before_perms
    assert {u.pk: set(u.groups.values_list("pk", flat=True)) for u in User.objects.all()} == before_roles
    assert (
        list(Policy.objects.order_by("pk").values()),
        list(PolicyVersion.objects.order_by("pk").values()),
        list(PolicyCategory.objects.order_by("pk").values()),
        list(PolicyAttachment.objects.order_by("pk").values()),
    ) == before_policy
