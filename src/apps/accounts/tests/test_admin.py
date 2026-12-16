"""User, role and department administration (TC-UA-11..15, 22, 23; SOD-05/06; BR-01.04/05)."""

import pytest
from django.contrib.auth.models import Group, Permission
from django.test import Client

from apps.accounts import services
from apps.accounts.models import Department, User
from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessRuleViolation

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _last(action):
    return AuditLog.objects.filter(action=action).order_by("-sequence").first()


def _roles(user):
    return set(user.groups.values_list("name", flat=True))


NEW_USER = {
    "username": "emp_it",
    "full_name": "Nhân Viên IT",
    "email": "emp_it@example.org",
    "job_title": "Kỹ sư",
    "phone": "0900000000",
    "password1": "Khoi-Tao-Manh-2026!",
    "password2": "Khoi-Tao-Manh-2026!",
}


@pytest.mark.tc("TC-UA-22")
def test_admin_creates_updates_deactivates_user_without_delete(admin1):
    c = _client(admin1)
    dept = Department.objects.create(code="IT", name="Phòng CNTT")
    r = c.post("/admin-panel/users/new/", {**NEW_USER, "department": dept.pk})
    assert r.status_code == 302
    user = User.objects.get(username="emp_it")
    assert _roles(user) == {"Employee"} and user.must_change_password
    assert user.password.startswith("argon2$argon2id$")
    created = _last("USER_CREATED")
    assert created.actor_id == admin1.pk and created.changes["department"] == "IT"
    assert "Khoi-Tao" not in str(created.changes)

    # duplicate email (case-insensitive) rejected
    r = c.post("/admin-panel/users/new/", {**NEW_USER, "username": "other", "email": "EMP_IT@example.org"})
    assert r.status_code == 200 and "Email đã được sử dụng." in r.content.decode()

    r = c.post(
        f"/admin-panel/users/{user.pk}/edit/",
        {
            "full_name": "Tên Mới",
            "email": "emp_it@example.org",
            "department": dept.pk,
            "job_title": "",
            "phone": "",
        },
    )
    assert r.status_code == 302
    assert _last("USER_UPDATED").changes["full_name"] == {"old": "Nhân Viên IT", "new": "Tên Mới"}

    # active session is ended on deactivation; login then refused
    user_client = Client()
    user_client.force_login(user)
    r = c.post(f"/admin-panel/users/{user.pk}/deactivate/", {"reason": "Nghỉ việc"})
    assert r.status_code == 302
    user.refresh_from_db()
    assert not user.is_active
    assert user_client.get("/admin-panel/users/").status_code == 302
    assert User.objects.filter(pk=user.pk).exists()  # no hard delete
    assert _last("USER_DEACTIVATED").changes["reason"] == "Nghỉ việc"

    # no delete route exists
    assert c.post(f"/admin-panel/users/{user.pk}/delete/").status_code == 404


def test_create_user_rejects_weak_password(admin1):
    r = _client(admin1).post(
        "/admin-panel/users/new/", {**NEW_USER, "password1": "12345678", "password2": "12345678"}
    )
    assert r.status_code == 200 and not User.objects.filter(username="emp_it").exists()


@pytest.mark.tc("TC-UA-11")
def test_role_assignment_takes_effect_and_is_audited(admin1, make_user):
    emp_it = make_user("emp_it")
    c_emp = _client(emp_it)
    assert c_emp.get("/admin-panel/users/").status_code == 403
    r = _client(admin1).post(
        f"/admin-panel/users/{emp_it.pk}/roles/", {"roles": [Group.objects.get(name="Auditor").pk]}
    )
    assert r.status_code == 302
    assert c_emp.get("/admin-panel/users/").status_code == 200  # no re-login needed
    entry = _last("ROLE_ASSIGNED")
    assert entry.changes["roles"] == {"old": ["Employee"], "new": ["Auditor", "Employee"]}
    assert entry.changes["added"] == ["Auditor"]


@pytest.mark.tc("TC-UA-12")
def test_role_permission_change_takes_effect(admin1, make_user):
    author = make_user("reviewer1", "Policy Reviewer")
    c_author = _client(author)
    assert c_author.get("/admin-panel/departments/").status_code == 403
    group = Group.objects.get(name="Policy Reviewer")
    perm = Permission.objects.get(content_type__app_label="accounts", codename="view_department")
    r = _client(admin1).post(f"/admin-panel/roles/{group.pk}/", {"permissions": [perm.pk]})
    assert r.status_code == 302
    assert c_author.get("/admin-panel/departments/").status_code == 200
    entry = _last("ROLE_PERMISSIONS_CHANGED")
    assert entry.changes == {
        "role": "Policy Reviewer",
        "added": ["accounts.view_department"],
        "removed": [
            "distribution.acknowledge_policy",
            "reports.view_dashboard",
            "reviews.view_review_schedule",
            "workflow.perform_review",
        ],
    }


def test_role_permission_catalogue_excludes_delete_permissions(admin1):
    group = Group.objects.get(name="Employee")
    perm = Permission.objects.get(content_type__app_label="accounts", codename="delete_user")
    r = _client(admin1).post(f"/admin-panel/roles/{group.pk}/", {"permissions": [perm.pk]})
    assert r.status_code == 200
    assert not group.permissions.filter(pk=perm.pk).exists()


def test_admin_cannot_edit_permissions_of_role_they_hold(admin1):
    group = Group.objects.get(name="Administrator")
    before = set(group.permissions.values_list("pk", flat=True))
    r = _client(admin1).post(f"/admin-panel/roles/{group.pk}/", {"permissions": []})
    assert r.status_code == 200 and "đang giữ" in r.content.decode()
    assert set(group.permissions.values_list("pk", flat=True)) == before
    assert _last("ROLE_PERMISSIONS_CHANGED").result == "DENIED"


@pytest.mark.tc("TC-UA-13")
def test_admin_cannot_assign_roles_to_self(admin1):
    approver = Group.objects.get(name="Policy Approver")
    r = _client(admin1).post(
        f"/admin-panel/users/{admin1.pk}/roles/",
        {"roles": [approver.pk, Group.objects.get(name="Administrator").pk]},
    )
    assert r.status_code == 200
    assert "Policy Approver" not in _roles(admin1)
    entry = _last("ROLE_ASSIGNED")
    assert entry.result == "DENIED" and entry.actor_id == admin1.pk
    assert entry.failure_reason.startswith("SOD_VIOLATION")


@pytest.mark.tc("TC-UA-13")
def test_admin_cannot_lock_or_unlock_self(admin1):
    with pytest.raises(BusinessRuleViolation):
        services.lock_user(admin1, admin1, "x")
    with pytest.raises(BusinessRuleViolation):
        services.unlock_user(admin1, admin1)
    assert _last("ACCOUNT_UNLOCKED").result == "DENIED"


@pytest.mark.tc("TC-UA-14")
def test_admin_role_removable_only_while_another_admin_remains(admin1, admin2):
    services.assign_roles(admin2, admin1, Group.objects.filter(name="Employee"))  # 2 admins -> allowed
    assert "Administrator" not in _roles(admin1)
    assert services._active_admin_ids() == {admin2.pk}  # noqa: SLF001


@pytest.mark.tc("TC-UA-14")
def test_cannot_lock_or_deactivate_last_active_admin(admin1, make_user):
    # Only admin1 is an Administrator. A delegated operator holds user-management perms
    # through another role and tries to lock / deactivate admin1.
    operator = make_user("operator")
    role = Group.objects.create(name="User Operator")
    role.permissions.set(
        Permission.objects.filter(
            content_type__app_label="accounts", codename__in=["lock_user", "change_user", "assign_role"]
        )
    )
    operator.groups.add(role)
    operator = User.objects.get(pk=operator.pk)
    for call in (
        lambda: services.lock_user(operator, admin1, "x"),
        lambda: services.deactivate_user(operator, admin1, "x"),
        lambda: services.assign_roles(operator, admin1, []),
    ):
        with pytest.raises(BusinessRuleViolation) as exc:
            call()
        assert "cuối cùng" in exc.value.message
    admin1.refresh_from_db()
    assert admin1.is_active and not admin1.is_locked and "Administrator" in _roles(admin1)


def test_auditor_cannot_be_combined_with_business_roles(admin1, auditor1):
    with pytest.raises(BusinessRuleViolation) as exc:
        services.assign_roles(admin1, auditor1, Group.objects.filter(name__in=["Auditor", "Policy Approver"]))
    assert exc.value.code == "SOD_VIOLATION"
    assert _roles(auditor1) == {"Auditor", "Employee"}


def test_employee_role_always_kept(admin1, make_user):
    u = make_user("u", "Policy Author")
    services.assign_roles(admin1, u, [])
    assert _roles(u) == {"Employee"}


@pytest.mark.tc("TC-UA-15")
def test_profile_mass_assignment_ignored(emp_hr):
    dept = Department.objects.create(code="HR", name="Phòng Nhân sự")
    admin_group = Group.objects.get(name="Administrator")
    c = _client(emp_hr)
    r = c.post(
        "/accounts/profile/",
        {
            "full_name": "Tên Mới",
            "job_title": "Chuyên viên",
            "phone": "0911",
            "email": "hacker@example.org",
            "department": dept.pk,
            "groups": [admin_group.pk],
            "is_superuser": "on",
            "is_staff": "on",
            "is_locked": "on",
            "username": "root",
            "must_change_password": "",
            "user_permissions": [1, 2, 3],
        },
    )
    assert r.status_code == 302
    emp_hr.refresh_from_db()
    assert (emp_hr.full_name, emp_hr.job_title, emp_hr.phone) == ("Tên Mới", "Chuyên viên", "0911")
    assert emp_hr.email == "emp_hr@example.org" and emp_hr.department is None
    assert emp_hr.username == "emp_hr" and not emp_hr.is_superuser and not emp_hr.is_staff
    assert not emp_hr.is_locked and _roles(emp_hr) == {"Employee"}
    assert not emp_hr.user_permissions.exists()
    assert set(_last("PROFILE_UPDATED").changes) == {"full_name", "job_title", "phone"}


def test_force_password_change_and_admin_reset(admin1, emp_hr):
    c_emp = _client(emp_hr)
    c_admin = _client(admin1)
    assert c_admin.post(f"/admin-panel/users/{emp_hr.pk}/force-password/").status_code == 302
    r = c_emp.get("/")
    assert r.status_code == 302 and r.url == "/accounts/password/"
    r = c_admin.post(
        f"/admin-panel/users/{emp_hr.pk}/reset-password/",
        {"password1": "Tam-Thoi-Manh-2026!", "password2": "Tam-Thoi-Manh-2026!"},
    )
    assert r.status_code == 302
    emp_hr.refresh_from_db()
    assert emp_hr.check_password("Tam-Thoi-Manh-2026!") and emp_hr.must_change_password
    assert c_emp.get("/").status_code == 302  # session ended
    assert _last("PASSWORD_RESET_BY_ADMIN").actor_id == admin1.pk


def test_unknown_user_action_is_404(admin1, emp_hr):
    assert _client(admin1).post(f"/admin-panel/users/{emp_hr.pk}/promote/").status_code == 404


def test_system_user_hidden_from_admin_panel(admin1):
    system = User.objects.get(username="system")
    c = _client(admin1)
    assert c.get(f"/admin-panel/users/{system.pk}/").status_code == 404
    assert "system@localhost" not in c.get("/admin-panel/users/").content.decode()


@pytest.mark.tc("TC-UA-23")
def test_department_management(admin1, make_user):
    c = _client(admin1)
    assert c.post("/admin-panel/departments/new/", {"code": "attt", "name": "Phòng ATTT"}).status_code == 302
    attt = Department.objects.get(code="ATTT")
    assert _last("DEPARTMENT_CREATED").changes["code"] == "ATTT"

    r = c.post("/admin-panel/departments/new/", {"code": "ATTT", "name": "Trùng mã"})
    assert r.status_code == 200 and Department.objects.filter(code="ATTT").count() == 1

    child = Department.objects.create(code="SOC", name="Tổ SOC", parent=attt)
    # parent = itself is not offered; posting it is rejected
    r = c.post(
        f"/admin-panel/departments/{attt.pk}/edit/", {"code": "ATTT", "name": "Phòng ATTT", "parent": attt.pk}
    )
    assert r.status_code == 200
    # cycle through a child is rejected by the service
    with pytest.raises(BusinessRuleViolation):
        services.update_department(admin1, attt, {"parent": child})
    attt.refresh_from_db()
    assert attt.parent is None

    member = make_user("member", department=attt)
    # cannot deactivate while an active child exists
    c.post(f"/admin-panel/departments/{attt.pk}/status/", {"active": "0"})
    attt.refresh_from_db()
    assert attt.is_active
    c.post(f"/admin-panel/departments/{child.pk}/status/", {"active": "0"})
    c.post(f"/admin-panel/departments/{attt.pk}/status/", {"active": "0"})
    attt.refresh_from_db()
    member.refresh_from_db()
    assert not attt.is_active and member.department_id == attt.pk  # users stay linked
    assert _last("DEPARTMENT_DEACTIVATED").resource_id == str(attt.pk)


def test_actions_require_post_and_csrf(admin1, emp_hr):
    c = Client(enforce_csrf_checks=True)
    c.force_login(admin1)
    assert c.get(f"/admin-panel/users/{emp_hr.pk}/lock/").status_code == 405
    assert c.post(f"/admin-panel/users/{emp_hr.pk}/lock/", {"reason": "x"}).status_code == 403
    emp_hr.refresh_from_db()
    assert not emp_hr.is_locked


def test_service_rejections_are_audited_and_change_nothing(admin1, admin2, emp_hr):
    system = User.objects.get(username="system")
    cases = [
        (lambda: services.update_user(admin1, system, {"full_name": "x"}), "USER_UPDATED"),
        (lambda: services.deactivate_user(admin1, admin1, "x"), "USER_DEACTIVATED"),
        (lambda: services.activate_user(admin1, emp_hr), "USER_ACTIVATED"),
        (lambda: services.unlock_user(admin1, emp_hr), "ACCOUNT_UNLOCKED"),
        (lambda: services.force_password_change(admin1, admin1), "PASSWORD_CHANGE_FORCED"),
        (lambda: services.reset_password(admin1, system, "Bat-Ky-Mat-Khau-2026!"), "PASSWORD_RESET_BY_ADMIN"),
        (lambda: services.assign_roles(admin1, system, []), "ROLE_ASSIGNED"),
        (lambda: services.lock_user(admin1, system, "x"), "ACCOUNT_LOCKED"),
    ]
    for call, action in cases:
        with pytest.raises(BusinessRuleViolation):
            call()
        entry = _last(action)
        assert entry.result == "DENIED" and entry.actor_id == admin1.pk, action
    services.lock_user(admin1, emp_hr, "x")
    with pytest.raises(BusinessRuleViolation):
        services.lock_user(admin2, emp_hr, "again")


def test_services_recheck_permissions(emp_hr, admin1):
    """Defence in depth: services refuse callers without the permission even if a view forgot."""
    calls = [
        lambda: services.create_user(
            emp_hr, {"username": "x", "full_name": "x", "email": "x@example.org"}, "Bat-Ky-Mat-Khau-2026!"
        ),
        lambda: services.update_user(emp_hr, admin1, {"full_name": "x"}),
        lambda: services.lock_user(emp_hr, admin1, "x"),
        lambda: services.assign_roles(emp_hr, admin1, []),
        lambda: services.set_role_permissions(emp_hr, Group.objects.get(name="Auditor"), []),
        lambda: services.create_department(emp_hr, {"code": "XX", "name": "X"}),
    ]
    for call in calls:
        with pytest.raises(BusinessRuleViolation) as exc:
            call()
        assert exc.value.code == "PERMISSION_DENIED"
    assert not User.objects.filter(username="x").exists()
    assert not Department.objects.filter(code="XX").exists()


def test_user_list_filters(admin1, make_user):
    dept = Department.objects.create(code="HR", name="Phòng Nhân sự")
    make_user("hr_person", department=dept)
    locked = make_user("locked_person")
    User.objects.filter(pk=locked.pk).update(is_locked=True)
    c = _client(admin1)
    body = c.get("/admin-panel/users/?department=HR").content.decode()
    assert "hr_person" in body and "locked_person" not in body
    body = c.get("/admin-panel/users/?status=locked").content.decode()
    assert "locked_person" in body and "hr_person" not in body
    body = c.get("/admin-panel/users/?role=Administrator&q=admin").content.decode()
    assert "admin1" in body and "hr_person" not in body
    assert c.get("/admin-panel/users/?status=inactive").status_code == 200


def test_reactivate_user_and_department(admin1, emp_hr):
    services.deactivate_user(admin1, emp_hr, "Tạm nghỉ")
    services.activate_user(admin1, emp_hr)
    emp_hr.refresh_from_db()
    assert emp_hr.is_active and _last("USER_ACTIVATED").result == "SUCCESS"

    parent = Department.objects.create(code="P", name="Cha")
    child = Department.objects.create(code="C1", name="Con", parent=parent)
    services.set_department_active(admin1, child, False)
    services.set_department_active(admin1, parent, False)
    with pytest.raises(BusinessRuleViolation):
        services.set_department_active(admin1, child, True)  # parent inactive
    services.set_department_active(admin1, parent, True)
    services.set_department_active(admin1, child, True)
    with pytest.raises(BusinessRuleViolation):
        services.set_department_active(admin1, child, True)  # already active
    assert _last("DEPARTMENT_ACTIVATED").resource_id == str(child.pk)


def test_create_department_denied_is_audited(emp_hr):
    with pytest.raises(BusinessRuleViolation):
        services.create_department(emp_hr, {"code": "XX", "name": "X"})
    entry = _last("DEPARTMENT_CREATED")
    assert entry.result == "DENIED" and entry.failure_reason.startswith("PERMISSION_DENIED")
