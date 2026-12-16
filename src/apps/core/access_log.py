"""Record every 403 response as an ACCESS_DENIED audit event (FR-01.14, FR-07.06)."""

import logging

from django.db import DatabaseError

from apps.core.request_meta import RequestMeta

logger = logging.getLogger(__name__)


class AccessDeniedAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code == 403:
            self._record(request, response)
        return response

    @staticmethod
    def _record(request, response) -> None:
        from apps.audit.models import Category, Result
        from apps.audit.services import record_event

        user = getattr(request, "user", None)
        actor = user if user is not None and user.is_authenticated else None
        reason = getattr(response, "audit_reason", None) or (
            "CSRF_FAILURE" if getattr(request, "_csrf_failure", False) else "PERMISSION_DENIED"
        )
        try:
            record_event(
                category=Category.ACCESS,
                action="ACCESS_DENIED",
                result=Result.DENIED,
                actor=actor,
                resource_type="url",
                resource_id=request.path[:64],
                changes={"method": request.method, "path": request.path[:300]},
                failure_reason=reason,
                request_meta=RequestMeta.from_request(request),
            )
        except DatabaseError:
            # Never turn a 403 into a 500; the technical log keeps the trace.
            logger.exception("Could not record ACCESS_DENIED audit event")
