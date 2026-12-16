"""Append-only history/comments/decisions (BR-07.01 spirit, DATABASE_DESIGN §3.8) and role grants."""

from django.db import migrations

TABLES = ("workflow_workflowtransition", "workflow_reviewcomment", "workflow_approvaldecision")

GRANTS = {
    "Policy Author": [("workflow", "submit_for_review"), ("workflow", "submit_for_approval")],
    "Policy Reviewer": [("workflow", "perform_review")],
    "Policy Approver": [
        ("workflow", "approve_version"),
        ("workflow", "publish_version"),
        ("workflow", "withdraw_policy"),
        ("workflow", "archive_policy"),
    ],
}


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

    from django.contrib.auth.management import create_permissions

    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for role, perms in GRANTS.items():
        group = Group.objects.get(name=role)
        for app_label, codename in perms:
            group.permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))


def backwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for table in TABLES:
        if vendor == "postgresql":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_append_only ON {table};")
        elif vendor == "sqlite":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_update;")
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_delete;")


class Migration(migrations.Migration):
    dependencies = [
        ("workflow", "0001_initial"),
        ("audit", "0002_append_only_triggers"),
        ("accounts", "0002_seed_roles"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
