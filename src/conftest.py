"""Shared pytest configuration.

`postgres_only` tests are skipped on SQLite and must be reported as Not Run
for that environment (ADR-020, TEST_PLAN §7) - never as Pass.
"""

import secrets

import pytest
from django.db import connection


def pytest_collection_modifyitems(config, items):
    if connection.vendor == "postgresql":
        return
    skip = pytest.mark.skip(reason="postgres_only: Not Run on SQLite (ADR-020)")
    for item in items:
        if "postgres_only" in item.keywords:
            item.add_marker(skip)


# ---------------------------------------------------------------- shared fixtures

# Random per test run: no credential literal in the repository.
TEST_PASSWORD = "Kt-" + secrets.token_urlsafe(18)


@pytest.fixture
def make_user(db):
    """Create an active user with the given role names (Employee always added)."""
    from django.contrib.auth.models import Group

    from apps.accounts.models import User

    def factory(
        username, *roles, department=None, must_change_password=False, password=TEST_PASSWORD, **extra
    ):
        user = User.objects.create_user(
            username,
            email=f"{username}@example.org",
            full_name=extra.pop("full_name", username.replace("_", " ").title()),
            password=password,
            department=department,
            must_change_password=must_change_password,
            **extra,
        )
        user.groups.set(Group.objects.filter(name__in={"Employee", *roles}))
        return user

    return factory


@pytest.fixture
def admin1(make_user):
    return make_user("admin1", "Administrator")


@pytest.fixture
def admin2(make_user):
    return make_user("admin2", "Administrator")


@pytest.fixture
def auditor1(make_user):
    return make_user("auditor1", "Auditor")


@pytest.fixture
def emp_hr(make_user):
    return make_user("emp_hr")


def login(client, user):
    client.force_login(user)
    return client
