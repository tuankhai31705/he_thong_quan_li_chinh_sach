"""Concurrency tests need data that other connections (threads) can see, i.e. really committed.

pytest-django's transactional mode flushes the whole database afterwards, which also deletes the
data created by migrations (roles, system user) and breaks every later test. Instead this folder
overrides the `db` fixture: tests run in autocommit and afterwards only the rows they created are
removed with TRUNCATE (row-level append-only triggers do not block TRUNCATE) and targeted deletes.
"""

import pytest
from django.apps import apps as django_apps
from django.db import connection

from apps.distribution.tests.conftest import approve, approved, approved_pending, rev1  # noqa: F401
from apps.policies.tests.conftest import (  # noqa: F401
    approver1,
    author1,
    author2,
    category,
    dept_hr,
    dept_it,
    hr_emp,
    it_emp,
    make_policy,
    policy_data,
    private_media,
)

WIPED_APPS = ("audit", "policies", "workflow", "distribution", "notifications")


def _wipe() -> None:
    tables = sorted(
        {
            model._meta.db_table
            for label in WIPED_APPS
            for model in django_apps.get_app_config(label).get_models(include_auto_created=True)
        }
    )
    with connection.cursor() as cursor:
        cursor.execute("TRUNCATE TABLE " + ", ".join(f'"{t}"' for t in tables) + " CASCADE")  # noqa: S608
        cursor.execute(
            "DELETE FROM accounts_user_groups WHERE user_id IN "
            "(SELECT id FROM accounts_user WHERE username <> 'system')"
        )
        cursor.execute(
            "DELETE FROM accounts_user_user_permissions WHERE user_id IN "
            "(SELECT id FROM accounts_user WHERE username <> 'system')"
        )
        cursor.execute("DELETE FROM accounts_user WHERE username <> 'system'")
        cursor.execute("DELETE FROM accounts_department")


@pytest.fixture
def db(django_db_setup, django_db_blocker):  # noqa: F811 - intentionally replaces pytest-django's `db`
    with django_db_blocker.unblock():
        _wipe()
        yield
        _wipe()
