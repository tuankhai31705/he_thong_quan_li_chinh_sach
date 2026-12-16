import pytest

from apps.accounts.models import Department
from apps.policies import services
from apps.policies.models import PolicyCategory


@pytest.fixture(autouse=True)
def private_media(settings, tmp_path):
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(tmp_path / "private")},
        },
    }
    return tmp_path / "private"


@pytest.fixture
def dept_hr(db):
    return Department.objects.create(code="HR", name="Phòng Nhân sự")


@pytest.fixture
def dept_it(db):
    return Department.objects.create(code="IT", name="Phòng CNTT")


@pytest.fixture
def category(db):
    return PolicyCategory.objects.create(code="ACCESS", name="Kiểm soát truy cập")


@pytest.fixture
def author1(make_user, dept_hr):
    return make_user("author1", "Policy Author", department=dept_hr)


@pytest.fixture
def author2(make_user, dept_hr):
    return make_user("author2", "Policy Author", department=dept_hr)


@pytest.fixture
def approver1(make_user, dept_hr):
    return make_user("approver1", "Policy Approver", department=dept_hr)


@pytest.fixture
def hr_emp(make_user, dept_hr):
    return make_user("hr_emp", department=dept_hr)


@pytest.fixture
def it_emp(make_user, dept_it):
    return make_user("it_emp", department=dept_it)


@pytest.fixture
def policy_data(category, dept_hr):
    return {
        "code": "POL-101",
        "category": category,
        "owner_department": dept_hr,
        "applies_to_all": False,
        "scope_departments": [dept_hr],
        "review_cycle_months": 12,
        "title": "Chính sách mật khẩu",
        "purpose": "Bảo vệ tài khoản.",
        "scope_text": "Toàn bộ nhân viên Phòng Nhân sự.",
        "content": "# Mật khẩu\n\nDùng tối thiểu 12 ký tự.",
        "classification": "INTERNAL",
    }


@pytest.fixture
def make_policy(author1, policy_data):
    def factory(actor=None, **overrides):
        return services.create_policy(actor or author1, {**policy_data, **overrides})

    return factory
