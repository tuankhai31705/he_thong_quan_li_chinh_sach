"""Expected HTTP status per (role, method, route) for TC-UA-16.

Placeholders {user} / {dept} / {role} are filled by the test with real object ids.
Codes: 200 page, 302 redirect after success/validation, 403 forbidden.
Every new route must be added here (test_all_routes_have_expectations enforces it).
"""

ROLES = ("ADM", "AUT", "REV", "APP", "EMP", "AUD")

# route name -> (method, path template, {role: expected status})
EXPECTATIONS = {
    "core:home": ("GET", "/", dict.fromkeys(ROLES, 200)),
    "accounts:profile": ("GET", "/accounts/profile/", dict.fromkeys(ROLES, 200)),
    "accounts:password_change": ("GET", "/accounts/password/", dict.fromkeys(ROLES, 200)),
    "accounts:user_list": (
        "GET",
        "/admin-panel/users/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUD": 200},
    ),
    "accounts:user_detail": (
        "GET",
        "/admin-panel/users/{user}/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUD": 200},
    ),
    "accounts:user_create": ("GET", "/admin-panel/users/new/", {**dict.fromkeys(ROLES, 403), "ADM": 200}),
    "accounts:user_update": (
        "GET",
        "/admin-panel/users/{user}/edit/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200},
    ),
    "accounts:user_roles": (
        "GET",
        "/admin-panel/users/{user}/roles/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200},
    ),
    "accounts:user_reset_password": (
        "GET",
        "/admin-panel/users/{user}/reset-password/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200},
    ),
    "accounts:user_action": (
        "POST",
        "/admin-panel/users/{user}/force-password/",
        {**dict.fromkeys(ROLES, 403), "ADM": 302},
    ),
    "accounts:department_list": (
        "GET",
        "/admin-panel/departments/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUD": 200},
    ),
    "accounts:department_create": (
        "GET",
        "/admin-panel/departments/new/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200},
    ),
    "accounts:department_update": (
        "GET",
        "/admin-panel/departments/{dept}/edit/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200},
    ),
    "accounts:department_status": (
        "POST",
        "/admin-panel/departments/{dept}/status/",
        {**dict.fromkeys(ROLES, 403), "ADM": 302},
    ),
    "accounts:role_list": (
        "GET",
        "/admin-panel/roles/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUD": 200},
    ),
    "accounts:role_detail": (
        "GET",
        "/admin-panel/roles/{role}/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUD": 200},
    ),
    # ---- Module 02 (policy owned by the AUT user; the policy is a DRAFT, so only owner/Auditor see it)
    "policies:list": ("GET", "/policies/", dict.fromkeys(ROLES, 200)),
    "policies:create": ("GET", "/policies/new/", {**dict.fromkeys(ROLES, 403), "AUT": 200}),
    "policies:category_list": (
        "GET",
        "/policies/categories/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "APP": 200},
    ),
    "policies:category_create": (
        "GET",
        "/policies/categories/new/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "APP": 200},
    ),
    "policies:category_update": (
        "GET",
        "/policies/categories/{category}/edit/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "APP": 200},
    ),
    "policies:category_status": (
        "POST",
        "/policies/categories/{category}/status/",
        {**dict.fromkeys(ROLES, 403), "AUT": 302, "APP": 302},
    ),
    "policies:detail": ("GET", "/policies/{policy}/", {**dict.fromkeys(ROLES, 404), "AUT": 200, "AUD": 200}),
    "policies:metadata": (
        "GET",
        "/policies/{policy}/metadata/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "APP": 200},
    ),
    "policies:version_detail": (
        "GET",
        "/versions/{version}/",
        {**dict.fromkeys(ROLES, 404), "AUT": 200, "AUD": 200},
    ),
    "policies:version_edit": ("GET", "/versions/{version}/edit/", {**dict.fromkeys(ROLES, 403), "AUT": 200}),
    "policies:attachment_upload": (
        "POST",
        "/versions/{version}/attachments/",
        {**dict.fromkeys(ROLES, 403), "AUT": 302},
    ),
    "policies:attachment_download": (
        "GET",
        "/attachments/{attachment}/download/",
        {**dict.fromkeys(ROLES, 404), "AUT": 200, "AUD": 200},
    ),
    "policies:attachment_remove": (
        "POST",
        "/attachments/{attachment}/remove/",
        {**dict.fromkeys(ROLES, 403), "AUT": 302},
    ),
    "policies:markdown_preview": ("POST", "/markdown/preview/", {**dict.fromkeys(ROLES, 403), "AUT": 200}),
    "notifications:list": ("GET", "/notifications/", dict.fromkeys(ROLES, 200)),
    "notifications:read_all": ("POST", "/notifications/read-all/", dict.fromkeys(ROLES, 302)),
    "notifications:read": ("POST", "/notifications/999999/read/", dict.fromkeys(ROLES, 302)),
    "workflow:review_queue": ("GET", "/workflow/reviews/", {**dict.fromkeys(ROLES, 403), "REV": 200}),
    "workflow:review_detail": ("GET", "/workflow/reviews/999999/", {**dict.fromkeys(ROLES, 403), "REV": 404}),
    "workflow:review_action": (
        "POST",
        "/workflow/reviews/999999/complete/",
        {**dict.fromkeys(ROLES, 403), "REV": 404},
    ),
    "workflow:approval_queue": ("GET", "/workflow/approvals/", {**dict.fromkeys(ROLES, 403), "APP": 200}),
    "workflow:approval_detail": (
        "GET",
        "/workflow/approvals/999999/",
        {**dict.fromkeys(ROLES, 403), "APP": 404},
    ),
    "workflow:approval_action": (
        "POST",
        "/workflow/approvals/999999/approve/",
        {**dict.fromkeys(ROLES, 403), "APP": 404},
    ),
    "distribution:my_policies": ("GET", "/me/policies/", dict.fromkeys(ROLES, 200)),
    "distribution:my_policy_detail": ("GET", "/me/policies/999999/", dict.fromkeys(ROLES, 404)),
    "distribution:acknowledge": ("POST", "/me/policies/999999/acknowledge/", dict.fromkeys(ROLES, 404)),
    "distribution:my_acknowledgements": ("GET", "/me/acknowledgements/", dict.fromkeys(ROLES, 200)),
    "distribution:publish_queue": (
        "GET",
        "/distribution/publish/",
        {**dict.fromkeys(ROLES, 403), "APP": 200},
    ),
    "distribution:publish": (
        "GET",
        "/versions/{version}/publish/",
        {**dict.fromkeys(ROLES, 403), "APP": 404},
    ),
    "distribution:publication_detail": (
        "GET",
        "/distribution/999999/",
        {**dict.fromkeys(ROLES, 403), "AUT": 404, "APP": 404, "AUD": 404},
    ),
    "distribution:publication_action": (
        "POST",
        "/distribution/999999/remind/",
        {**dict.fromkeys(ROLES, 403), "AUT": 404, "APP": 404},
    ),
    "policies:new_version": (
        "GET",
        "/policies/{policy}/new-version/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200},
    ),
    "policies:compare": (
        "GET",
        "/policies/{policy}/compare/?a=1&b=1",
        {**dict.fromkeys(ROLES, 404), "AUT": 404, "AUD": 404},
    ),
    # Auditor and Approver hold policies.verify_integrity (RBAC_MATRIX); running a check only
    # appends an integrity record, so these POSTs are intentionally not in WRITE_ENDPOINTS.
    "integrity:overview": ("GET", "/integrity/", {**dict.fromkeys(ROLES, 403), "APP": 200, "AUD": 200}),
    "integrity:run_all": ("POST", "/integrity/run/", {**dict.fromkeys(ROLES, 403), "APP": 302, "AUD": 302}),
    "integrity:verify_version": (
        "POST",
        "/versions/{version}/verify/",
        {**dict.fromkeys(ROLES, 403), "APP": 404, "AUD": 302},
    ),
    "reviews:schedule": (
        "GET",
        "/reviews/schedule/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "REV": 200, "APP": 200, "AUD": 200},
    ),
    "reviews:task_detail": (
        "GET",
        "/reviews/tasks/999999/",
        {**dict.fromkeys(ROLES, 403), "AUT": 404, "REV": 404, "APP": 404, "AUD": 404},
    ),
    "reviews:task_result": (
        "POST",
        "/reviews/tasks/999999/result/",
        {**dict.fromkeys(ROLES, 403), "AUT": 404, "REV": 404, "APP": 404, "AUD": 404},
    ),
    "reviews:task_cancel": (
        "POST",
        "/reviews/tasks/999999/cancel/",
        {**dict.fromkeys(ROLES, 403), "AUT": 404, "REV": 404, "APP": 404, "AUD": 404},
    ),
    "reviews:task_new_version": (
        "POST",
        "/reviews/tasks/999999/new-version/",
        {**dict.fromkeys(ROLES, 403), "AUT": 404},
    ),
    "reviews:assign": (
        "GET",
        "/policies/{policy}/assign-review/",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "APP": 404},
    ),
    "reviews:withdraw": (
        "GET",
        "/versions/{version}/withdraw/",
        {**dict.fromkeys(ROLES, 403), "APP": 404},
    ),
    "reviews:withdrawals": (
        "GET",
        "/reviews/withdrawals/",
        {**dict.fromkeys(ROLES, 403), "APP": 200, "AUD": 200},
    ),
    "audit:log_list": ("GET", "/audit/", {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUD": 200}),
    "audit:log_detail": ("GET", "/audit/999999/", {**dict.fromkeys(ROLES, 403), "ADM": 404, "AUD": 404}),
    "audit:export": ("GET", "/audit/export/", {**dict.fromkeys(ROLES, 403), "AUD": 200}),
    # The Auditor may run the verification (RBAC_MATRIX); it only appends an audit event.
    "audit:verify": ("POST", "/audit/verify/", {**dict.fromkeys(ROLES, 403), "AUD": 200}),
    "reports:dashboard": (
        "GET",
        "/dashboard/",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUT": 200, "REV": 200, "APP": 200, "AUD": 200},
    ),
    "reports:api_summary": (
        "GET",
        "/api/v1/dashboard/summary",
        {**dict.fromkeys(ROLES, 403), "ADM": 200, "AUT": 200, "REV": 200, "APP": 200, "AUD": 200},
    ),
    "reports:api_chart": (
        "GET",
        "/api/v1/dashboard/charts/by-category",
        {**dict.fromkeys(ROLES, 403), "AUT": 200, "REV": 200, "APP": 200, "AUD": 200},
    ),
    "reports:index": ("GET", "/reports/", {**dict.fromkeys(ROLES, 403), "APP": 200, "AUD": 200}),
    "reports:report": ("GET", "/reports/reviews/", {**dict.fromkeys(ROLES, 403), "APP": 200, "AUD": 200}),
    "reports:export": (
        "GET",
        "/reports/reviews/export.csv",
        {**dict.fromkeys(ROLES, 403), "APP": 200, "AUD": 200},
    ),
    "workflow:transition": (
        "POST",
        "/versions/{version}/workflow/submit-review/",
        {**dict.fromkeys(ROLES, 403), "AUT": 302, "APP": 404},
    ),
}

# Routes that are public or session-only and therefore not part of the role matrix.
EXCLUDED = {"healthz", "accounts:login", "accounts:logout"}

# Write endpoints (POST) used by TC-UA-21: Auditor must get 403/404 on all of them.
WRITE_ENDPOINTS = [
    "/admin-panel/users/new/",
    "/admin-panel/users/{user}/edit/",
    "/admin-panel/users/{user}/roles/",
    "/admin-panel/users/{user}/reset-password/",
    "/admin-panel/users/{user}/lock/",
    "/admin-panel/users/{user}/unlock/",
    "/admin-panel/users/{user}/force-password/",
    "/admin-panel/users/{user}/deactivate/",
    "/admin-panel/users/{user}/activate/",
    "/admin-panel/departments/new/",
    "/admin-panel/departments/{dept}/edit/",
    "/admin-panel/departments/{dept}/status/",
    "/admin-panel/roles/{role}/",
    "/policies/new/",
    "/policies/categories/new/",
    "/policies/categories/{category}/edit/",
    "/policies/categories/{category}/status/",
    "/policies/{policy}/metadata/",
    "/policies/{policy}/new-version/",
    "/policies/{policy}/assign-review/",
    "/versions/{version}/withdraw/",
    "/reviews/tasks/999999/result/",
    "/reviews/tasks/999999/cancel/",
    "/reviews/tasks/999999/new-version/",
    "/versions/{version}/edit/",
    "/versions/{version}/attachments/",
    "/attachments/{attachment}/remove/",
    "/markdown/preview/",
    "/versions/{version}/workflow/submit-review/",
    "/versions/{version}/workflow/discard/",
    "/workflow/reviews/999999/complete/",
    "/workflow/approvals/999999/approve/",
    "/me/policies/999999/acknowledge/",
    "/distribution/999999/remind/",
]
