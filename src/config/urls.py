from django.conf import settings
from django.urls import include, path

from apps.core import views as core_views

urlpatterns = [
    path("healthz", core_views.healthz, name="healthz"),
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.policies.urls")),
    path("", include("apps.workflow.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.distribution.urls")),
    path("", include("apps.integrity.urls")),
    path("", include("apps.reviews.urls")),
    path("", include("apps.audit.urls")),
    path("", include("apps.reports.urls")),
]

if settings.ADMIN_ENABLED:  # ADR-017: off by default, never in production
    from django.contrib import admin

    urlpatterns.append(path("django-admin/", admin.site.urls))

handler403 = "apps.core.views_errors.permission_denied"
handler404 = "apps.core.views_errors.page_not_found"
handler500 = "apps.core.views_errors.server_error"
