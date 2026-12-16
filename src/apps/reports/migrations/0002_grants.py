"""Role grants for Module 08 (RBAC_MATRIX)."""

from django.db import migrations

GRANTS = {
    "Administrator": [("reports", "view_dashboard")],
    "Policy Author": [("reports", "view_dashboard")],
    "Policy Reviewer": [("reports", "view_dashboard")],
    "Policy Approver": [
        ("reports", "view_dashboard"),
        ("reports", "view_reports"),
        ("reports", "export_reports"),
    ],
    "Auditor": [
        ("reports", "view_dashboard"),
        ("reports", "view_reports"),
        ("reports", "export_reports"),
    ],
}


def forwards(apps, schema_editor):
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
    dependencies = [("reports", "0001_initial"), ("accounts", "0002_seed_roles")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
