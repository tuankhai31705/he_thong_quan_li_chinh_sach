"""Concurrency on real row locks: TC-WF-20 (double approval), TC-VC-15 (double publication),
double acknowledgement. SQLite cannot exercise `select_for_update`, so these are postgres_only."""

import threading

import pytest
from django.db import connection
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation
from apps.distribution import services
from apps.distribution.models import Acknowledgement, PolicyPublication, PolicyRecipient
from apps.policies.models import PolicyVersion
from apps.workflow import engine
from apps.workflow.models import ApprovalDecision

pytestmark = pytest.mark.postgres_only  # data is really committed: see conftest.py in this folder


def _race(count, work):
    """Run `work(i)` in `count` threads released together; return (results, errors)."""
    barrier = threading.Barrier(count)
    results, errors = [], []

    def runner(i):
        try:
            barrier.wait(timeout=10)
            results.append(work(i))
        except BusinessRuleViolation as exc:
            errors.append(exc.code)
        except Exception as exc:  # noqa: BLE001 - surface unexpected failures to the assertion
            errors.append(f"UNEXPECTED {type(exc).__name__}: {exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=runner, args=(i,)) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return results, errors


@pytest.mark.tc("TC-WF-20")
def test_concurrent_approval_has_a_single_winner(approved_pending, approver1):
    version = approved_pending
    results, errors = _race(
        2, lambda i: engine.perform_transition(version_id=version.pk, action="approve", actor=approver1)
    )
    assert len(results) == 1, (results, errors)
    assert len(errors) == 1 and not errors[0].startswith("UNEXPECTED"), errors
    assert ApprovalDecision.objects.count() == 1
    assert PolicyVersion.objects.get(pk=version.pk).status == "APPROVED"


@pytest.mark.tc("TC-VC-15")
def test_concurrent_publication_creates_one_publication(approved, approver1):
    results, errors = _race(
        3,
        lambda i: engine.perform_transition(
            version_id=approved.pk,
            action="publish",
            actor=approver1,
            effective_date=timezone.localdate(),
            targets=[{"type": "ALL"}],
        ),
    )
    assert len(results) == 1, (results, errors)
    assert not any(e.startswith("UNEXPECTED") for e in errors), errors
    assert PolicyPublication.objects.filter(version=approved).count() == 1
    assert PolicyVersion.objects.get(pk=approved.pk).status == "EFFECTIVE"


def test_concurrent_acknowledgement_records_once(approved, approver1, hr_emp):
    engine.perform_transition(
        version_id=approved.pk,
        action="publish",
        actor=approver1,
        effective_date=timezone.localdate(),
        targets=[{"type": "ALL"}],
    )
    recipient = PolicyRecipient.objects.get(version=approved, user=hr_emp)
    results, errors = _race(3, lambda i: services.acknowledge(hr_emp, recipient.pk, confirmed=True))
    assert len(results) == 1, (results, errors)
    assert not any(e.startswith("UNEXPECTED") for e in errors), errors
    assert Acknowledgement.objects.filter(version=approved, user=hr_emp).count() == 1
