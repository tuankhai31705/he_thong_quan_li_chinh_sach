"""Grant Module 02 permissions to the seeded roles (RBAC_MATRIX §3)."""

from django.db import migrations

GRANTS = {
    "Policy Author": [
        ("policies", "add_policy"),
        ("policies", "add_policyversion"),
        ("policies", "change_policyversion"),
        ("policies", "manage_category"),
        ("policies", "change_policy_metadata"),
    ],
    "Policy Approver": [
        ("policies", "manage_category"),
        ("policies", "change_policy_metadata"),
        ("policies", "manage_any_policy"),
        ("policies", "verify_integrity"),
    ],
    "Auditor": [("policies", "view_all_policies"), ("policies", "verify_integrity")],
}


def grant(apps, schema_editor):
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


class Migration(migrations.Migration):
    dependencies = [
        ("policies", "0002_integrity_triggers"),
        ("accounts", "0002_seed_roles"),
    ]
    operations = [migrations.RunPython(grant, migrations.RunPython.noop)]
