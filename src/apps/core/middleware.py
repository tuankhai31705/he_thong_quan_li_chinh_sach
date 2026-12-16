import uuid

from urllib.parse import unquote

from django.conf import settings
from django.http import HttpResponseBadRequest

from .request_meta import current_request_id


class RequestIDMiddleware:
    """Assign a server-generated UUID to every request (client values are ignored)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = str(uuid.uuid4())
        request.request_id = request_id
        token = current_request_id.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            current_request_id.reset(token)
        response["X-Request-ID"] = request_id
        return response


class NullByteMiddleware:
    """Reject NUL bytes in the path or query string with 400 (review finding R-04): PostgreSQL cannot
    store them, so a raw `?q=%00` reaching an ORM filter ended in HTTP 500."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw = request.META.get("QUERY_STRING", "") + request.META.get("PATH_INFO", "")
        if chr(0) in unquote(raw) or "%00" in raw.lower():
            return HttpResponseBadRequest("Yêu cầu không hợp lệ.", content_type="text/plain; charset=utf-8")
        return self.get_response(request)


class SecurityHeadersMiddleware:
    """Headers not covered by Django/django-csp: Permissions-Policy and no-store for
    authenticated pages (SECURITY_DESIGN §4)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        policy = getattr(settings, "PERMISSIONS_POLICY", "")
        if policy:
            response.setdefault("Permissions-Policy", policy)
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            response["Cache-Control"] = "no-store"
        return response
