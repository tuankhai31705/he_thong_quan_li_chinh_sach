import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import Department, User

pytestmark = pytest.mark.django_db


@pytest.mark.tc("TC-UA-06")
def test_password_stored_with_argon2id():
    user = User.objects.create_user(
        "u1", email="u1@example.org", full_name="U Một", password="Correct-Horse-9-Battery"
    )
    user.refresh_from_db()
    assert user.password.startswith("argon2$argon2id$")
    assert "Correct-Horse-9-Battery" not in user.password
    assert user.check_password("Correct-Horse-9-Battery")


def test_email_unique_case_insensitive():
    User.objects.create_user("a", email="Same@Example.org", full_name="A")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("b", email="same@example.org", full_name="B")


def test_system_user_cannot_be_active():
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(
            username="svc_system",
            email="svc@example.invalid",
            full_name="System",
            is_system=True,
            is_active=True,
        )


def test_department_cannot_be_its_own_parent():
    d = Department.objects.create(code="ATTT", name="Phòng An toàn thông tin")
    d.parent_id = d.pk
    with pytest.raises(IntegrityError), transaction.atomic():
        d.save()


def test_seeded_system_actor_cannot_log_in():
    system = User.objects.get(username="system")
    assert system.is_system and not system.is_active
    assert not system.has_usable_password()


def test_create_admin_command(monkeypatch):
    from django.core.management import CommandError, call_command

    from apps.audit.models import AuditLog

    monkeypatch.setenv("BOOTSTRAP_PW", "Khoi-Tao-Quan-Tri-2026!")
    call_command(
        "create_admin",
        username="root_admin",
        email="root@example.org",
        full_name="Quản trị",
        password_env="BOOTSTRAP_PW",
    )
    user = User.objects.get(username="root_admin")
    assert set(user.groups.values_list("name", flat=True)) == {"Administrator", "Employee"}
    assert not user.is_superuser and user.must_change_password
    assert user.has_perm("accounts.assign_role")
    entry = AuditLog.objects.filter(action="USER_CREATED").latest("sequence")
    assert entry.actor_id is None and "Khoi-Tao" not in str(entry.changes)

    monkeypatch.setenv("WEAK_PW", "12345678")
    with pytest.raises(CommandError):
        call_command(
            "create_admin", username="weak", email="weak@example.org", full_name="W", password_env="WEAK_PW"
        )
