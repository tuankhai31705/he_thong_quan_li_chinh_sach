from django.shortcuts import render


def csrf_failure(request, reason=""):
    request._csrf_failure = True
    return render(request, "errors/403.html", {"csrf": True}, status=403)


def permission_denied(request, exception=None):
    return render(request, "errors/403.html", status=403)


def page_not_found(request, exception=None):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    return render(
        request, "errors/500.html", {"request_id": getattr(request, "request_id", None)}, status=500
    )
