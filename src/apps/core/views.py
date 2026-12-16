import logging

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from apps.accounts import roles

from .permissions import PermissionRequiredMixin, public_view

logger = logging.getLogger(__name__)


@public_view
@never_cache
@require_GET
def healthz(request):
    """Liveness + DB check. Reveals no version or error details (API_SPECIFICATION §3.1)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        logger.exception("Health check database failure")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


class HomeView(PermissionRequiredMixin, TemplateView):
    """Landing page after login. Business dashboards arrive with Module 08."""

    required_permissions = ()
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        user = self.request.user
        return {
            **super().get_context_data(**kwargs),
            "user_roles": [roles.role_label(n) for n in sorted(user.groups.values_list("name", flat=True))],
        }
