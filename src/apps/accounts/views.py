"""Thin views: forms validate input, services enforce rules and write audit events."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import views as auth_views
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import TemplateView

from apps.core.exceptions import BusinessRuleViolation
from apps.core.permissions import ACCESS_ATTR, PermissionRequiredMixin
from apps.core.request_meta import RequestMeta

from . import roles, selectors, services
from .forms import (
    AdminSetPasswordForm,
    DepartmentForm,
    LoginForm,
    ProfileForm,
    ReasonForm,
    RoleAssignForm,
    RolePermissionsForm,
    UserCreateForm,
    UserUpdateForm,
)
from .models import Department

User = get_user_model()


def _meta(request):
    return RequestMeta.from_request(request)


def _apply_validation_error(form, exc: ValidationError) -> None:
    if hasattr(exc, "error_dict"):
        for field, errors in exc.error_dict.items():
            form.add_error(field if field in form.fields else None, errors)
    else:
        form.add_error(None, exc)


# ---------------------------------------------------------------- authentication


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


setattr(LoginView, ACCESS_ATTR, "public")


class LogoutView(auth_views.LogoutView):
    """Django's LogoutView accepts POST only (GET → 405, TC-UA-20)."""


setattr(LogoutView, ACCESS_ATTR, "public")


@method_decorator(sensitive_post_parameters(), name="dispatch")
class PasswordChangeView(PermissionRequiredMixin, auth_views.PasswordChangeView):
    required_permissions = ()
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("core:home")

    def form_valid(self, form):
        response = super().form_valid(form)  # saves hash + update_session_auth_hash
        services.password_changed(
            self.request.user, meta=_meta(self.request), keep_session_key=self.request.session.session_key
        )
        messages.success(self.request, "Đã đổi mật khẩu. Các phiên đăng nhập khác đã bị hủy.")
        return response


class ProfileView(PermissionRequiredMixin, View):
    required_permissions = ()
    template_name = "accounts/profile.html"

    def get(self, request):
        return render(request, self.template_name, {"form": ProfileForm(instance=request.user)})

    def post(self, request):
        form = ProfileForm(request.POST, instance=User.objects.get(pk=request.user.pk))
        if form.is_valid():
            # Only the three whitelisted fields reach the service (TC-UA-15).
            services.update_profile(request.user, form.cleaned_data, meta=_meta(request))
            messages.success(request, "Đã cập nhật hồ sơ.")
            return redirect("accounts:profile")
        return render(request, self.template_name, {"form": form})


# ---------------------------------------------------------------- users


class UserListView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.view_user",)

    def get(self, request):
        filters = {k: request.GET.get(k, "").strip()[:100] for k in ("q", "department", "role", "status")}
        page = Paginator(selectors.user_list(**filters), 25).get_page(request.GET.get("page"))
        return render(
            request,
            "accounts/user_list.html",
            {
                "page": page,
                "filters": filters,
                "departments": Department.objects.order_by("name"),
                "roles": roles.ALL_ROLES,
            },
        )


class UserCreateView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.add_user",)

    @method_decorator(sensitive_post_parameters())
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def get(self, request):
        return render(request, "accounts/user_form.html", {"form": UserCreateForm(), "creating": True})

    def post(self, request):
        form = UserCreateForm(request.POST)
        if form.is_valid():
            try:
                user = services.create_user(
                    request.user, form.cleaned_data, form.cleaned_data["password1"], meta=_meta(request)
                )
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, f"Đã tạo tài khoản {user.username}.")
                return redirect("accounts:user_detail", pk=user.pk)
        return render(request, "accounts/user_form.html", {"form": form, "creating": True})


def _get_user(pk):
    return get_object_or_404(User, pk=pk, is_system=False)


class UserDetailView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.view_user",)

    def get(self, request, pk):
        target = _get_user(pk)
        return render(
            request,
            "accounts/user_detail.html",
            {
                "target": target,
                "target_roles": sorted(target.groups.values_list("name", flat=True)),
                "is_self": target.pk == request.user.pk,
                "reason_form": ReasonForm(),
            },
        )


class UserUpdateView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.change_user",)

    def get(self, request, pk):
        target = _get_user(pk)
        return render(
            request, "accounts/user_form.html", {"form": UserUpdateForm(instance=target), "target": target}
        )

    def post(self, request, pk):
        target = _get_user(pk)
        form = UserUpdateForm(request.POST, instance=User.objects.get(pk=target.pk))
        if form.is_valid():
            try:
                services.update_user(request.user, target, form.cleaned_data, meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Đã cập nhật tài khoản.")
                return redirect("accounts:user_detail", pk=target.pk)
        return render(request, "accounts/user_form.html", {"form": form, "target": target})


class UserActionView(PermissionRequiredMixin, View):
    """POST-only state actions on an account; each maps to one service."""

    http_method_names = ["post"]
    ACTIONS = {
        "lock": ("accounts.lock_user", True, "Đã khóa tài khoản."),
        "unlock": ("accounts.lock_user", False, "Đã mở khóa tài khoản."),
        "force-password": (
            "accounts.lock_user",
            False,
            "Người dùng sẽ phải đổi mật khẩu ở lần truy cập tới.",
        ),
        "deactivate": ("accounts.change_user", True, "Đã vô hiệu hóa tài khoản."),
        "activate": ("accounts.change_user", False, "Đã kích hoạt tài khoản."),
    }
    any_permissions = ("accounts.lock_user", "accounts.change_user")

    def has_permission(self) -> bool:
        spec = self.ACTIONS.get(self.kwargs.get("action"))
        if spec is None:
            raise Http404
        return self.request.user.has_perm(spec[0])

    def post(self, request, pk, action):
        target = _get_user(pk)
        _perm, needs_reason, ok_message = self.ACTIONS[action]
        reason = ""
        if needs_reason:
            form = ReasonForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Vui lòng nhập lý do (tối đa 500 ký tự).")
                return redirect("accounts:user_detail", pk=pk)
            reason = form.cleaned_data["reason"]
        meta = _meta(request)
        try:
            if action == "lock":
                services.lock_user(request.user, target, reason, meta=meta)
            elif action == "unlock":
                services.unlock_user(request.user, target, meta=meta)
            elif action == "force-password":
                services.force_password_change(request.user, target, meta=meta)
            elif action == "deactivate":
                services.deactivate_user(request.user, target, reason, meta=meta)
            else:
                services.activate_user(request.user, target, meta=meta)
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, ok_message)
        return redirect("accounts:user_detail", pk=pk)


@method_decorator(sensitive_post_parameters(), name="dispatch")
class UserResetPasswordView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.lock_user",)

    def get(self, request, pk):
        target = _get_user(pk)
        return render(
            request,
            "accounts/user_reset_password.html",
            {"form": AdminSetPasswordForm(target), "target": target},
        )

    def post(self, request, pk):
        target = _get_user(pk)
        form = AdminSetPasswordForm(target, request.POST)
        if form.is_valid():
            try:
                services.reset_password(
                    request.user, target, form.cleaned_data["password1"], meta=_meta(request)
                )
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            else:
                messages.success(request, "Đã đặt mật khẩu tạm thời; người dùng phải đổi khi đăng nhập.")
                return redirect("accounts:user_detail", pk=pk)
        return render(request, "accounts/user_reset_password.html", {"form": form, "target": target})


class UserRolesView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.assign_role",)

    def _render(self, request, target, form):
        return render(
            request,
            "accounts/user_roles.html",
            {"form": form, "target": target, "is_self": target.pk == request.user.pk},
        )

    def get(self, request, pk):
        target = _get_user(pk)
        return self._render(request, target, RoleAssignForm(initial={"roles": list(target.groups.all())}))

    def post(self, request, pk):
        target = _get_user(pk)
        form = RoleAssignForm(request.POST)
        if form.is_valid():
            try:
                services.assign_roles(request.user, target, form.cleaned_data["roles"], meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            else:
                messages.success(request, "Đã cập nhật vai trò.")
                return redirect("accounts:user_detail", pk=pk)
        return self._render(request, target, form)


# ---------------------------------------------------------------- departments


class DepartmentListView(PermissionRequiredMixin, TemplateView):
    required_permissions = ("accounts.view_department",)
    template_name = "accounts/department_list.html"

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "departments": selectors.department_list()}


class DepartmentFormView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.manage_department",)

    def get(self, request, pk=None):
        dept = get_object_or_404(Department, pk=pk) if pk else None
        return render(
            request, "accounts/department_form.html", {"form": DepartmentForm(instance=dept), "dept": dept}
        )

    def post(self, request, pk=None):
        dept = get_object_or_404(Department, pk=pk) if pk else None
        form = DepartmentForm(request.POST, instance=Department.objects.get(pk=dept.pk) if dept else None)
        if form.is_valid():
            try:
                if dept:
                    services.update_department(request.user, dept, form.cleaned_data, meta=_meta(request))
                else:
                    services.create_department(request.user, form.cleaned_data, meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Đã lưu phòng ban.")
                return redirect("accounts:department_list")
        return render(request, "accounts/department_form.html", {"form": form, "dept": dept})


class DepartmentStatusView(PermissionRequiredMixin, View):
    required_permissions = ("accounts.manage_department",)
    http_method_names = ["post"]

    def post(self, request, pk):
        dept = get_object_or_404(Department, pk=pk)
        active = request.POST.get("active") == "1"
        try:
            services.set_department_active(request.user, dept, active, meta=_meta(request))
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, "Đã cập nhật trạng thái phòng ban.")
        return redirect("accounts:department_list")


# ---------------------------------------------------------------- roles


class RoleListView(PermissionRequiredMixin, TemplateView):
    """Admin manages; Auditor views read-only (UI_DESIGN S21)."""

    any_permissions = ("accounts.manage_role", "audit.view_auditlog")
    template_name = "accounts/role_list.html"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "roles": selectors.role_list(),
            "can_manage": self.request.user.has_perm("accounts.manage_role"),
        }


class RoleDetailView(PermissionRequiredMixin, View):
    any_permissions = ("accounts.manage_role", "audit.view_auditlog")

    def _context(self, request, group, form):
        perms = group.permissions.select_related("content_type").order_by(
            "content_type__app_label", "codename"
        )
        held = request.user.groups.filter(pk=group.pk).exists()
        return {
            "role": group,
            "form": form,
            "role_perms": perms,
            "can_manage": request.user.has_perm("accounts.manage_role") and not held,
            "holds_role": held,
            "members": group.user_set.filter(is_system=False).order_by("username")[:200],
        }

    def get(self, request, pk):
        group = get_object_or_404(Group, pk=pk)
        form = RolePermissionsForm(initial={"permissions": list(group.permissions.all())})
        return render(request, "accounts/role_detail.html", self._context(request, group, form))

    def post(self, request, pk):
        if not request.user.has_perm("accounts.manage_role"):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        group = get_object_or_404(Group, pk=pk)
        form = RolePermissionsForm(request.POST)
        if form.is_valid():
            try:
                services.set_role_permissions(
                    request.user, group, form.cleaned_data["permissions"], meta=_meta(request)
                )
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            else:
                messages.success(request, "Đã cập nhật quyền của vai trò.")
                return redirect(reverse("accounts:role_detail", args=[group.pk]))
        return render(request, "accounts/role_detail.html", self._context(request, group, form))
