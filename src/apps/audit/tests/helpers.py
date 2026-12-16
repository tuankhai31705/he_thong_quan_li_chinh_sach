"""Test-only helpers that simulate a privileged database user (TEST_PLAN §4).

They disable the append-only triggers inside the test transaction so tests can
tamper with rows and check that verification detects it. Never used outside tests.
"""

from contextlib import contextmanager

from django.db import connection

TABLE = "audit_auditlog"


@contextmanager
def audit_triggers_disabled():
    with connection.cursor() as cursor:
        if connection.vendor == "postgresql":
            cursor.execute(f"ALTER TABLE {TABLE} DISABLE TRIGGER USER")
            try:
                yield cursor
            finally:
                cursor.execute(f"ALTER TABLE {TABLE} ENABLE TRIGGER USER")
        else:
            cursor.execute(f"DROP TRIGGER trg_{TABLE}_no_update")
            cursor.execute(f"DROP TRIGGER trg_{TABLE}_no_delete")
            try:
                yield cursor
            finally:
                for op in ("UPDATE", "DELETE"):
                    cursor.execute(
                        f"CREATE TRIGGER trg_{TABLE}_no_{op.lower()} BEFORE {op} ON {TABLE} "
                        f"BEGIN SELECT RAISE(ABORT, 'table {TABLE} is append-only'); END;"
                    )
