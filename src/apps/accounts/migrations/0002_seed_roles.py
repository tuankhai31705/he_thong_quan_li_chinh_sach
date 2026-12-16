"""Seed the six roles with Module-01/07 permissions and the inactive `system` actor.

Later apps grant their own permissions to these roles in their own data migrations.
"""

from django.db import migrations

ROLE_PERMISSIONS = {
    "Administrator": [
        ("accounts", "view_user"),
        ("accounts", "add_user"),
        ("accounts", "change_user"),
        ("accounts", "lock_user"),
        ("accounts", "assign_role"),
        ("accounts", "manage_role"),
        ("accounts", "view_department"),
        ("accounts", "manage_department"),
        ("audit", "view_security_log"),
    ],
    "Policy Author": [],
    "Policy Reviewer": [],
    "Policy Approver": [],
    "Employee": [],
    "Auditor": [
        ("accounts", "view_user"),
        ("accounts", "view_department"),
        ("audit", "view_auditlog"),
        ("audit", "view_security_log"),
        ("audit", "export_auditlog"),
        ("audit", "verify_audit_chain"),
    ],
}


def seed(apps, schema_editor):
    from django.contrib.auth.hashers import make_password
    from django.contrib.auth.management import create_permissions

    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    User = apps.get_model("accounts", "User")

    for role, perms in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=role)
        for app_label, codename in perms:
            group.permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))

    if not User.objects.filter(username="system").exists():
        User.objects.create(
            username="system",
            full_name="Hệ thống",
            email="system@localhost.invalid",
            password=make_password(None),  # unusable: "!" + random suffix
            is_active=False,
            is_system=True,
            must_change_password=False,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("audit", "0002_append_only_triggers"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
