# ruff: noqa: F811
import pytest
from django.utils import timezone

from apps.distribution.tests.conftest import (  # noqa: F401
    approve,
    approved,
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
def auditor(make_user):
    return make_user("aud1", "Auditor")


@pytest.fixture
def admin(make_user):
    return make_user("adm1", "Administrator")


@pytest.fixture
def publish(approver1):
    def run(version, **kw):
        kw.setdefault("effective_date", timezone.localdate())
        kw.setdefault("targets", [{"type": "ALL"}])
        return engine.perform_transition(version_id=version.pk, action="publish", actor=approver1, **kw)

    return run


@pytest.fixture
def world(make_policy, approve, publish, author1, author2, rev1, approver1):
    """author1: P1 effective, P2 draft, P3 pending review, P4 pending approval, P5 withdrawn;
    author2: P6 effective. P1 is also the one reviewed by rev1 (assignment on P3)."""
    from apps.workflow import engine as e

    data = {}
    data["p1"] = publish(approve(make_policy(code="POL-001")))
    data["p2"] = make_policy(code="POL-002")
    p3 = make_policy(code="POL-003")
    e.perform_transition(version_id=p3.pk, action="submit_review", actor=author1, reviewers=[rev1])
    data["p3"] = p3
    p4 = make_policy(code="POL-004")
    e.perform_transition(version_id=p4.pk, action="submit_review", actor=author1, reviewers=[rev1])
    e.perform_transition(version_id=p4.pk, action="complete_review", actor=rev1)
    e.perform_transition(version_id=p4.pk, action="submit_approval", actor=author1, approver=approver1)
    data["p4"] = p4
    p5 = publish(approve(make_policy(code="POL-005")))
    e.perform_transition(
        version_id=p5.pk,
        action="withdraw",
        actor=approver1,
        comment="hết hạn",
        decision_number="1/QĐ",
        decision_date=timezone.localdate(),
        confirm_code="POL-005",
    )
    data["p5"] = p5
    data["p6"] = publish(approve(make_policy(code="POL-006", actor=author2), author=author2))
    return data
