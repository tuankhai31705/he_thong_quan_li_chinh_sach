"""T13.01: the demo organisation is built through real services and stays verifiable."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from apps.accounts.models import Department, User
from apps.audit.models import AuditLog
from apps.audit.verification import run_verification
from apps.integrity.services import run_integrity_check
from apps.policies.models import Policy

pytestmark = pytest.mark.django_db

EXPECTED = {
    "POL-101": ("ACTIVE", {"EFFECTIVE", "DRAFT"}),
    "POL-102": ("ACTIVE", {"SUPERSEDED", "EFFECTIVE"}),
    "POL-103": ("ACTIVE", {"EFFECTIVE"}),
    "POL-104": ("DRAFT", {"PENDING_APPROVAL"}),
    "POL-105": ("DRAFT", {"REVIEWED"}),
    "POL-106": ("DRAFT", {"PENDING_REVIEW"}),
    "POL-107": ("DRAFT", {"REVISION_REQUIRED"}),
    "POL-108": ("DRAFT", {"DRAFT"}),
    "POL-109": ("WITHDRAWN", {"WITHDRAWN"}),
    "POL-110": ("ARCHIVED", {"ARCHIVED"}),
    "POL-111": ("DRAFT", {"APPROVED"}),
}


@pytest.fixture
def seeded(settings):
    settings.DEMO_DATA_ENABLED = True
    call_command("seed_demo", stdout=StringIO())


def test_refuses_to_run_unless_demo_enabled(settings):
    settings.DEMO_DATA_ENABLED = False
    with pytest.raises(CommandError):
        call_command("seed_demo", stdout=StringIO())
    assert not User.objects.filter(username="demo_admin").exists()


def test_seed_creates_every_lifecycle_state(seeded):
    assert Department.objects.filter(code__in=["IT", "HR", "FIN", "OPS", "SEC"]).count() == 5
    assert User.objects.filter(username__startswith="demo_").count() == 30
    for code, (status, version_statuses) in EXPECTED.items():
        policy = Policy.objects.get(code=code)
        assert policy.status == status, code
        assert set(policy.versions.values_list("status", flat=True)) == version_statuses, code
    assert AuditLog.objects.filter(action="DEMO_DATA_SEEDED").count() == 1


def test_seed_keeps_audit_chain_and_hashes_valid(seeded):
    assert run_verification().ok
    run = run_integrity_check(User.objects.get(username="demo_auditor1"))
    assert run.versions_checked == 13 and run.mismatch_count == 0


def test_second_run_is_refused(seeded):
    with pytest.raises(CommandError):
        call_command("seed_demo", stdout=StringIO())


@pytest.mark.parametrize(
    "username,path",
    [
        ("demo_admin", "/admin-panel/users/"),
        ("demo_author_sec", "/policies/"),
        ("demo_reviewer_it", "/workflow/reviews/"),
        ("demo_approver1", "/dashboard/"),
        ("demo_auditor1", "/audit/"),
        ("demo_emp_hr1", "/policies/"),
        ("demo_emp_hr1", "/"),
    ],
)
def test_demo_accounts_can_open_their_pages(seeded, username, path):
    client = Client()
    client.force_login(User.objects.get(username=username))
    assert client.get(path).status_code == 200


def test_employee_does_not_see_confidential_policy_of_another_department(seeded):
    client = Client()
    client.force_login(User.objects.get(username="demo_emp_hr1"))
    confidential = Policy.objects.get(code="POL-103")
    assert client.get(f"/policies/{confidential.pk}/").status_code == 404
