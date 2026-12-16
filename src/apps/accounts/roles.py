"""Role catalogue (RBAC_MATRIX §1, §3). Roles are Django Groups; code checks only permissions."""

ADMINISTRATOR = "Administrator"
POLICY_AUTHOR = "Policy Author"
POLICY_REVIEWER = "Policy Reviewer"
POLICY_APPROVER = "Policy Approver"
EMPLOYEE = "Employee"
AUDITOR = "Auditor"

# Display names for the UI. The Group names above stay English: they are code identifiers.
ROLE_LABELS = {
    ADMINISTRATOR: "Quản trị viên",
    POLICY_AUTHOR: "Tác giả chính sách",
    POLICY_REVIEWER: "Người thẩm định",
    POLICY_APPROVER: "Người phê duyệt",
    EMPLOYEE: "Nhân viên",
    AUDITOR: "Kiểm toán viên",
}


def role_label(name: str) -> str:
    return ROLE_LABELS.get(name, name)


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
