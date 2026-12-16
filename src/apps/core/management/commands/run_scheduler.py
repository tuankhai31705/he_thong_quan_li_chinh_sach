"""Minimal periodic job runner for the `scheduler` container (ADR-006).

Jobs are management commands. Later phases add their commands to JOBS
(run_effective_transitions, send_review_reminders, ...). A failing job is logged
and does not stop the others.
"""

import logging
import time
from dataclasses import dataclass

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import close_old_connections

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Job:
    command: str
    interval_seconds: int


JOBS = [
    Job("verify_audit_chain", 24 * 3600),
    Job("export_audit_checkpoint", 24 * 3600),
    Job("clearsessions", 24 * 3600),
    Job("run_effective_transitions", 15 * 60),
    Job("send_ack_reminders", 24 * 3600),
    Job("verify_integrity", 24 * 3600),
    Job("send_review_reminders", 24 * 3600),
]


def run_due_jobs(last_run: dict[str, float], now: float) -> list[str]:
    executed = []
    for job in JOBS:
        previous = last_run.get(job.command)
        if previous is not None and now - previous < job.interval_seconds:
            continue
        last_run[job.command] = now
        try:
            call_command(job.command)
            executed.append(job.command)
        except SystemExit as exc:  # verify_audit_chain exits 2 on problems
            logger.error("Job %s exited with %s", job.command, exc.code)
        except Exception:
            logger.exception("Job %s failed", job.command)
        finally:
            close_old_connections()
    return executed


class Command(BaseCommand):
    help = "Run periodic jobs forever (or once with --once)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run every job once and exit.")
        parser.add_argument("--tick", type=int, default=60, help="Seconds between due-checks.")

    def handle(self, *args, once=False, tick=60, **options):
        last_run: dict[str, float] = {}
        while True:
            executed = run_due_jobs(last_run, time.time())
            if executed:
                logger.info("Scheduler ran: %s", ", ".join(executed))
            if once:
                self.stdout.write(f"Ran: {', '.join(executed) or 'nothing'}")
                return
            time.sleep(tick)
