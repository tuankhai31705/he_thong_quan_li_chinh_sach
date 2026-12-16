"""URLconf used only by tests to exercise error handling and 403 auditing."""

from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.urls import path

from config.urls import handler403, handler404, handler500  # noqa: F401
from config.urls import urlpatterns as base_patterns


def forbidden(request):
    raise PermissionDenied


def boom(request):
    raise RuntimeError("test failure")


def ok_post(request):
    return HttpResponse("ok")


urlpatterns = [
    *base_patterns,
    path("t/forbidden", forbidden),
    path("t/boom", boom),
    path("t/post", ok_post),
]
