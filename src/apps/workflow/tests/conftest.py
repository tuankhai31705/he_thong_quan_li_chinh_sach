"""Reuse the policy-authoring fixtures (departments, authors, approver, make_policy)."""

from apps.distribution.tests.conftest import approve, approved, approved_pending, rev1  # noqa: E402, F401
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
