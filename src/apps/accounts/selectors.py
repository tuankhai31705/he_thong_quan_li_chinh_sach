from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models import Count, Q

from .models import Department

User = get_user_model()


def user_list(*, q: str = "", department: str = "", role: str = "", status: str = ""):
    qs = User.objects.filter(is_system=False).select_related("department").prefetch_related("groups")
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q))
    if department:
        qs = qs.filter(department__code=department)
    if role:
        qs = qs.filter(groups__name=role)
    if status == "active":
        qs = qs.filter(is_active=True, is_locked=False)
    elif status == "locked":
        qs = qs.filter(is_locked=True)
    elif status == "inactive":
        qs = qs.filter(is_active=False)
    return qs.order_by("username").distinct()


def department_list():
    return Department.objects.select_related("parent").annotate(user_count=Count("users")).order_by("name")


def role_list():
    return Group.objects.annotate(
        user_count=Count("user", distinct=True), perm_count=Count("permissions", distinct=True)
    ).order_by("name")
