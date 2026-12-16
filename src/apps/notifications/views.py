from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views import View

from apps.core.permissions import PermissionRequiredMixin

from . import services
from .models import Notification


class NotificationListView(PermissionRequiredMixin, View):
    required_permissions = ()

    def get(self, request):
        qs = Notification.objects.filter(recipient=request.user)
        if request.GET.get("unread") == "1":
            qs = qs.filter(is_read=False)
        page = Paginator(qs, 25).get_page(request.GET.get("page"))
        return render(request, "notifications/list.html", {"page": page, "filters": {}})


class NotificationReadView(PermissionRequiredMixin, View):
    """Only the owner's notifications can be marked read (others: silently ignored, no ID probing)."""

    required_permissions = ()
    http_method_names = ["post"]

    def post(self, request, pk):
        services.mark_read(request.user, pk)
        return redirect("notifications:list")


class NotificationReadAllView(PermissionRequiredMixin, View):
    required_permissions = ()
    http_method_names = ["post"]

    def post(self, request):
        count = services.mark_all_read(request.user)
        messages.success(request, f"Đã đánh dấu {count} thông báo là đã đọc.")
        return redirect("notifications:list")
