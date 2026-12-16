"""Test helper: simulate a DBA/attacker bypassing a protective trigger (rolled back with the test)."""

from django.db import connection

# logical name -> (table, sqlite trigger, postgresql trigger)
TRIGGERS = {
    "policyversion_content": (
        "policies_policyversion",
        "trg_policyversion_frozen",
        "trg_policyversion_guard",
    ),
    "policyversion_approval": (
        "policies_policyversion",
        "trg_policyversion_approval",
        "trg_policyversion_guard",
    ),
    "approvaldecision": (
        "workflow_approvaldecision",
        "trg_workflow_approvaldecision_no_update",
        "trg_workflow_approvaldecision_append_only",
    ),
}


def bypass(name: str) -> None:
    table, sqlite_name, pg_name = TRIGGERS[name]
    with connection.cursor() as cursor:
        if connection.vendor == "postgresql":
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")  # flush deferred FK checks, else ALTER fails
            cursor.execute(f"ALTER TABLE {table} DISABLE TRIGGER {pg_name}")  # noqa: S608 - fixed names
        else:
            cursor.execute(f"DROP TRIGGER {sqlite_name}")
