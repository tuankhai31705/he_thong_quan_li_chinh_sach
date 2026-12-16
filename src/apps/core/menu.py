"""Sidebar menu filtered by permission. Hiding items is only a UX aid:
every view still enforces permissions on the backend (RBAC_MATRIX §1).

Entries whose URL is not implemented yet are skipped (no dead links)."""

from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse


@dataclass(frozen=True)
class MenuItem:
    label: str
    url_name: str
    icon: str
    permission: str | None = None  # None = any authenticated user


MENU = [
    MenuItem("Tổng quan", "reports:dashboard", "speedometer2", "reports.view_dashboard"),
    MenuItem("Chính sách", "policies:list", "journal-text"),
    MenuItem("Danh mục chính sách", "policies:category_list", "tags", "policies.manage_category"),
    MenuItem("Thông báo", "notifications:list", "bell"),
    MenuItem("Cần xác nhận", "distribution:my_policies", "check2-square"),
    MenuItem("Chờ thẩm định", "workflow:review_queue", "search", "workflow.perform_review"),
    MenuItem("Chờ phê duyệt", "workflow:approval_queue", "patch-check", "workflow.approve_version"),
    MenuItem("Ban hành", "distribution:publish_queue", "megaphone", "workflow.publish_version"),
    MenuItem("Toàn vẹn", "integrity:overview", "shield-check", "policies.verify_integrity"),
    MenuItem("Lịch rà soát", "reviews:schedule", "calendar-check", "reviews.view_review_schedule"),
    MenuItem("Thu hồi", "reviews:withdrawals", "archive", "workflow.withdraw_policy"),
    MenuItem("Báo cáo", "reports:index", "bar-chart", "reports.view_reports"),
    MenuItem("Nhật ký kiểm toán", "audit:log_list", "shield-lock", None),
    MenuItem("Người dùng", "accounts:user_list", "people", "accounts.view_user"),
    MenuItem("Phòng ban", "accounts:department_list", "diagram-3", "accounts.view_department"),
    MenuItem("Vai trò và quyền", "accounts:role_list", "key", None),
    MenuItem("Cài đặt", "core:settings", "gear", "core.manage_settings"),
]

AUDIT_PERMISSIONS = ("audit.view_auditlog", "audit.view_security_log")
ROLE_PERMISSIONS = ("accounts.manage_role", "audit.view_auditlog")


def visible_menu(user) -> list[dict]:
    if user is None or not user.is_authenticated:
        return []
    items = []
    for item in MENU:
        if item.url_name == "audit:log_list":
            if not any(user.has_perm(p) for p in AUDIT_PERMISSIONS):
                continue
        elif item.url_name == "accounts:role_list":
            if not any(user.has_perm(p) for p in ROLE_PERMISSIONS):
                continue
        elif item.permission and not user.has_perm(item.permission):
            continue
        try:
            url = reverse(item.url_name)
        except NoReverseMatch:
            continue
        items.append({"label": item.label, "url": url, "icon": item.icon})
    return items
