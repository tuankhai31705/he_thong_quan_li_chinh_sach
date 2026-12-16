"""Review results and withdrawals are append-only; tasks are never deleted; role grants for Module 06."""

from django.db import migrations

GUARDED = {
    "reviews_policyreviewresult": ("UPDATE", "DELETE"),
    "reviews_policywithdrawal": ("UPDATE", "DELETE"),
    "reviews_policyreviewtask": ("DELETE",),
}

GRANTS = {
    "Policy Author": [("reviews", "add_policyreviewtask"), ("reviews", "view_review_schedule")],
    "Policy Reviewer": [("reviews", "view_review_schedule")],
    "Policy Approver": [("reviews", "add_policyreviewtask"), ("reviews", "view_review_schedule")],
    "Auditor": [("reviews", "view_review_schedule")],
}


def forwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for table, ops in GUARDED.items():
        if vendor == "postgresql":
            schema_editor.execute(
                f"CREATE TRIGGER trg_{table}_guard BEFORE {' OR '.join(ops)} ON {table} "  # nosec B608
                f"FOR EACH ROW EXECUTE FUNCTION isplm_block_modification();"
            )
        elif vendor == "sqlite":
            for op in ops:
                schema_editor.execute(
                    f"CREATE TRIGGER trg_{table}_no_{op.lower()} BEFORE {op} ON {table} "  # nosec B608
                    f"BEGIN SELECT RAISE(ABORT, 'table {table} is protected'); END;"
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
    for table, ops in GUARDED.items():
        if vendor == "postgresql":
            schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_guard ON {table};")
        elif vendor == "sqlite":
            for op in ops:
                schema_editor.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_{op.lower()};")


class Migration(migrations.Migration):
    dependencies = [
        ("reviews", "0001_initial"),
        ("audit", "0002_append_only_triggers"),
        ("accounts", "0002_seed_roles"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
