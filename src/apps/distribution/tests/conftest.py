# ruff: noqa: F811  (fixture arguments intentionally reuse the imported fixture names)
"""Reuse authoring fixtures and add helpers that drive a version through the real workflow."""

import pytest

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
from apps.workflow import engine


@pytest.fixture
def rev1(make_user, dept_hr):
    return make_user("rev1", "Policy Reviewer", department=dept_hr)


@pytest.fixture
def approve(author1, rev1, approver1):
    """Drive a fresh version DRAFT -> APPROVED through the Workflow Engine."""

    def run(version, author=None):
        author = author or author1
        engine.perform_transition(
            version_id=version.pk, action="submit_review", actor=author, reviewers=[rev1]
        )
        engine.perform_transition(version_id=version.pk, action="complete_review", actor=rev1)
        engine.perform_transition(
            version_id=version.pk, action="submit_approval", actor=author, approver=approver1
        )
        engine.perform_transition(version_id=version.pk, action="approve", actor=approver1)
        version.refresh_from_db()
        return version

    return run


@pytest.fixture
def approved(make_policy, approve):
    return approve(make_policy())


@pytest.fixture
def approved_pending(make_policy, author1, rev1, approver1):
    """A version waiting for the approver's decision (for approval concurrency)."""
    version = make_policy()
    engine.perform_transition(version_id=version.pk, action="submit_review", actor=author1, reviewers=[rev1])
    engine.perform_transition(version_id=version.pk, action="complete_review", actor=rev1)
    engine.perform_transition(
        version_id=version.pk, action="submit_approval", actor=author1, approver=approver1
    )
    version.refresh_from_db()
    return version
