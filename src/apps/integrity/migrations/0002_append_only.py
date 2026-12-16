"""Integrity runs and findings are append-only (a new run supersedes an old one)."""

from django.db import migrations

TABLES = ("integrity_integrityrun", "integrity_integrityfinding")


def forwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for table in TABLES:
        if vendor == "postgresql":
            schema_editor.execute(
                f"CREATE TRIGGER trg_{table}_append_only BEFORE UPDATE OR DELETE ON {table} "  # nosec B608
                f"FOR EACH ROW EXECUTE FUNCTION isplm_block_modification();"
            )
        elif vendor == "sqlite":
            for op in ("UPDATE", "DELETE"):
                schema_editor.execute(
                    f"CREATE TRIGGER trg_{table}_no_{op.lower()} BEFORE {op} ON {table} "  # nosec B608
                    f"BEGIN SELECT RAISE(ABORT, 'table {table} is append-only'); END;"
                )
        else:
            raise RuntimeError(f"Unsupported database vendor: {vendor}")


def backwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for table in TABLES:
        if vendor == "postgresql":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_append_only ON {table};")
        elif vendor == "sqlite":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_update;")
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_delete;")


class Migration(migrations.Migration):
    dependencies = [("integrity", "0001_initial"), ("audit", "0002_append_only_triggers")]
    operations = [migrations.RunPython(forwards, backwards)]
