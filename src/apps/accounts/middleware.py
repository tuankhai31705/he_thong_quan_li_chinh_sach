"""FR-01.15: a user flagged must_change_password can only reach the password-change
page, logout and static/health endpoints until the password is changed."""

from django.shortcuts import redirect
from django.urls import reverse

ALLOWED_URL_NAMES = ("accounts:password_change", "accounts:logout")


class ForcePasswordChangeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and getattr(user, "must_change_password", False):
            allowed = {reverse(name) for name in ALLOWED_URL_NAMES}
            if request.path not in allowed and not request.path.startswith(("/static/", "/healthz")):
                return redirect("accounts:password_change")
        return self.get_response(request)
