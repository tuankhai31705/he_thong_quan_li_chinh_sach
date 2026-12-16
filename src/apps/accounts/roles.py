"""Role catalogue (RBAC_MATRIX §1, §3). Roles are Django Groups; code checks only permissions."""

ADMINISTRATOR = "Administrator"
POLICY_AUTHOR = "Policy Author"
POLICY_REVIEWER = "Policy Reviewer"
POLICY_APPROVER = "Policy Approver"
EMPLOYEE = "Employee"
AUDITOR = "Auditor"

ALL_ROLES = (ADMINISTRATOR, POLICY_AUTHOR, POLICY_REVIEWER, POLICY_APPROVER, EMPLOYEE, AUDITOR)

# SOD-06: Auditor may not be combined with business-writing roles.
AUDITOR_INCOMPATIBLE = (POLICY_AUTHOR, POLICY_REVIEWER, POLICY_APPROVER)

# Apps whose permissions may be edited from the role screen (FR-01.07).
MANAGED_APP_LABELS = (
    "accounts",
    "audit",
    "core",
    "policies",
    "workflow",
    "distribution",
    "reviews",
    "reports",
)

# Permissions that must never be granted through the UI (no such codename should exist,
# but guard anyway in case a future model forgets default_permissions).
FORBIDDEN_CODENAMES = frozenset({"change_auditlog", "delete_auditlog", "add_auditlog", "delete_user"})

SYSTEM_USERNAME = "system"
