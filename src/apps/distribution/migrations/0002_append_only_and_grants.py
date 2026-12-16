"""Acknowledgements and distribution targets are append-only; nothing here is ever deleted;
role grants for Module 04."""

from django.db import migrations

# table -> operations blocked
GUARDED = {
    "distribution_acknowledgement": ("UPDATE", "DELETE"),
    "distribution_distributiontarget": ("UPDATE", "DELETE"),
    "distribution_policypublication": ("DELETE",),
    "distribution_policyrecipient": ("DELETE",),
}

GRANTS = {
    "Administrator": [("distribution", "acknowledge_policy")],
    "Policy Author": [
        ("distribution", "acknowledge_policy"),
        ("distribution", "manage_distribution"),
        ("distribution", "view_ack_status"),
    ],
    "Policy Reviewer": [("distribution", "acknowledge_policy")],
    "Policy Approver": [
        ("distribution", "acknowledge_policy"),
        ("distribution", "manage_distribution"),
        ("distribution", "view_ack_status"),
    ],
    "Employee": [("distribution", "acknowledge_policy")],
    "Auditor": [("distribution", "acknowledge_policy"), ("distribution", "view_ack_status")],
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
        ("distribution", "0001_initial"),
        ("audit", "0002_append_only_triggers"),
        ("accounts", "0002_seed_roles"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
