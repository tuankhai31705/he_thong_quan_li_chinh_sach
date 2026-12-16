import pytest
from django.core.management import call_command

from apps.audit.models import AuditCheckpoint
from apps.audit.services import record_event
from apps.core.management.commands.run_scheduler import JOBS, run_due_jobs

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def keep_test_connection(monkeypatch):
    """`close_old_connections` is right for the long-running scheduler but would close the
    connection that pytest-django holds open inside the test transaction (PostgreSQL)."""
    monkeypatch.setattr("apps.core.management.commands.run_scheduler.close_old_connections", lambda: None)


def test_run_once_executes_every_job(tmp_path, settings, capsys):
    settings.AUDIT_CHECKPOINT_DIR = tmp_path
    record_event(category="SYSTEM", action="SEED")
    call_command("run_scheduler", "--once")
    out = capsys.readouterr().out
    for job in JOBS:
        assert job.command in out
    assert AuditCheckpoint.objects.count() == 1


def test_jobs_not_rerun_before_interval(tmp_path, settings):
    settings.AUDIT_CHECKPOINT_DIR = tmp_path
    last = {}
    assert len(run_due_jobs(last, 1000.0)) == len(JOBS)
    assert run_due_jobs(last, 1060.0) == []
