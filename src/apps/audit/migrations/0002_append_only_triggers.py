"""DB-level append-only protection for audit tables (BR-07.01, DATABASE_DESIGN §1a, §3.13).

PostgreSQL: row triggers raise on UPDATE/DELETE (TRUNCATE is blocked in production by
not granting it to the application role - DATABASE_DESIGN §5).
SQLite (development): equivalent BEFORE UPDATE/DELETE triggers with RAISE(ABORT).
"""

from django.db import migrations

TABLES = ("audit_auditlog",)

PG_FUNCTION = """
CREATE OR REPLACE FUNCTION isplm_block_modification() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'table %% is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;
"""


def forwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == "postgresql":
        schema_editor.execute(PG_FUNCTION)
        for table in TABLES:
            schema_editor.execute(
                f"CREATE TRIGGER trg_{table}_append_only BEFORE UPDATE OR DELETE ON {table} "
                f"FOR EACH ROW EXECUTE FUNCTION isplm_block_modification();"
            )
    elif vendor == "sqlite":
        for table in TABLES:
            for op in ("UPDATE", "DELETE"):
                schema_editor.execute(
                    f"CREATE TRIGGER trg_{table}_no_{op.lower()} BEFORE {op} ON {table} "
                    f"BEGIN SELECT RAISE(ABORT, 'table {table} is append-only'); END;"
                )
    else:
        raise RuntimeError(f"Unsupported database vendor for audit triggers: {vendor}")


def backwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for table in TABLES:
        if vendor == "postgresql":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_append_only ON {table};")
        elif vendor == "sqlite":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_update;")
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_delete;")


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
