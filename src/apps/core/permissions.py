"""Deny-by-default access control helpers (RBAC_MATRIX §1, SECURITY_DESIGN §2).

Every URL must be served by either:
  * a class-based view using ``PermissionRequiredMixin`` with ``required_permissions``
    (empty tuple = any authenticated user) and/or ``any_permissions``, or
  * a function view decorated with ``@public_view`` or ``@permission_required_view``.
``apps/core/tests/test_url_access_declared.py`` fails for any URL that declares nothing.
"""

from collections.abc import Iterable
from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ImproperlyConfigured, PermissionDenied

from .exceptions import BusinessRuleViolation, ErrorCode

ACCESS_ATTR = "_access_declared"


def has_all(user, perms: Iterable[str]) -> bool:
    return all(user.has_perm(p) for p in perms)


def has_any(user, perms: Iterable[str]) -> bool:
    perms = list(perms)
    return not perms or any(user.has_perm(p) for p in perms)


def require_perm(user, perm: str) -> None:
    """Service-layer check (defence in depth: views check too)."""
    if user is None or not user.is_authenticated or not user.has_perm(perm):
        raise BusinessRuleViolation(ErrorCode.PERMISSION_DENIED, "Bạn không có quyền thực hiện thao tác này.")


class PermissionRequiredMixin(LoginRequiredMixin):
    required_permissions: tuple[str, ...] | None = None  # all of these
    any_permissions: tuple[str, ...] = ()  # at least one of these (if given)

    def get_required_permissions(self) -> tuple[str, ...]:
        if self.required_permissions is None and not self.any_permissions:
            raise ImproperlyConfigured(
                f"{type(self).__name__} must declare required_permissions or any_permissions"
            )
        return self.required_permissions or ()

    def has_permission(self) -> bool:
        user = self.request.user
        return has_all(user, self.get_required_permissions()) and has_any(user, self.any_permissions)

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not self.has_permission():
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


def public_view(func):
    setattr(func, ACCESS_ATTR, "public")
    return func


def permission_required_view(*perms: str, any_of: tuple[str, ...] = ()):
    def decorator(func):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not (has_all(request.user, perms) and has_any(request.user, any_of)):
                raise PermissionDenied
            return func(request, *args, **kwargs)

        setattr(wrapper, ACCESS_ATTR, "permission")
        return wrapper

    return decorator


def access_is_declared(callback) -> bool:
    if getattr(callback, ACCESS_ATTR, None):
        return True
    view_class = getattr(callback, "view_class", None)
    if view_class is None:
        return False
    if getattr(view_class, ACCESS_ATTR, None):
        return True
    return issubclass(view_class, PermissionRequiredMixin) and (
        view_class.required_permissions is not None or bool(view_class.any_permissions)
    )
