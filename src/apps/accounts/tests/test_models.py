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
            username="system",
            email="system@example.invalid",
            full_name="System",
            is_system=True,
            is_active=True,
        )


def test_department_cannot_be_its_own_parent():
    d = Department.objects.create(code="ATTT", name="Phòng An toàn thông tin")
    d.parent_id = d.pk
    with pytest.raises(IntegrityError), transaction.atomic():
        d.save()
