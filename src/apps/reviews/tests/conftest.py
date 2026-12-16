# ruff: noqa: F811
import pytest
from django.utils import timezone

from apps.distribution.tests.conftest import (  # noqa: F401
    approve,
    approved,
    approved_pending,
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
    rev1,
)
from apps.workflow import engine


@pytest.fixture
def effective(approved, approver1):
    """author1's policy (owner author1): v1.0 EFFECTIVE today, next review in 12 months."""
    engine.perform_transition(
        version_id=approved.pk,
        action="publish",
        actor=approver1,
        effective_date=timezone.localdate(),
        targets=[{"type": "ALL"}],
    )
    approved.refresh_from_db()
    return approved
