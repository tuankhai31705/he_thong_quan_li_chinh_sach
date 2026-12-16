"""Forms. None of them exposes is_superuser, is_staff, groups, user_permissions,
is_locked or is_system: those change only through services (TH-09, TH-24)."""

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group, Permission

from . import roles
from .models import Department
from .roles import FORBIDDEN_CODENAMES, MANAGED_APP_LABELS

User = get_user_model()


GENERIC_LOGIN_ERROR = "Tên đăng nhập hoặc mật khẩu không đúng, hoặc tài khoản tạm thời không đăng nhập được."


class LoginForm(AuthenticationForm):
    # BR-01.03: one message for wrong password, unknown user, inactive or locked account.
    error_messages = {"invalid_login": GENERIC_LOGIN_ERROR, "inactive": GENERIC_LOGIN_ERROR}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Tên đăng nhập"
        self.fields["password"].label = "Mật khẩu"


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "job_title", "phone"]


def _active_departments():
    return Department.objects.filter(is_active=True).order_by("name")


class UserCreateForm(forms.ModelForm):
    password1 = forms.CharField(label="Mật khẩu khởi tạo", widget=forms.PasswordInput, strip=False)
    password2 = forms.CharField(label="Nhập lại mật khẩu", widget=forms.PasswordInput, strip=False)

    class Meta:
        model = User
        fields = ["username", "full_name", "email", "department", "job_title", "phone"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = _active_departments()
        self.fields["email"].required = True
        self.fields["full_name"].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email đã được sử dụng.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Hai mật khẩu không khớp.")
        elif p1:
            candidate = User(
                username=cleaned.get("username") or "",
                email=cleaned.get("email") or "",
                full_name=cleaned.get("full_name") or "",
            )
            try:
                password_validation.validate_password(p1, candidate)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "email", "department", "job_title", "phone"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = _active_departments()
        if self.instance.department_id:
            qs = (qs | Department.objects.filter(pk=self.instance.department_id)).distinct()
        self.fields["department"].queryset = qs
        self.fields["email"].required = True
        self.fields["full_name"].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Email đã được sử dụng.")
        return email


class ReasonForm(forms.Form):
    reason = forms.CharField(label="Lý do", max_length=500, widget=forms.Textarea(attrs={"rows": 2}))


class AdminSetPasswordForm(forms.Form):
    password1 = forms.CharField(label="Mật khẩu tạm thời", widget=forms.PasswordInput, strip=False)
    password2 = forms.CharField(label="Nhập lại", widget=forms.PasswordInput, strip=False)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Hai mật khẩu không khớp.")
        elif p1:
            try:
                password_validation.validate_password(p1, self.user)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned


class RoleAssignForm(forms.Form):
    roles = forms.ModelMultipleChoiceField(
        label="Vai trò",
        queryset=Group.objects.order_by("name"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["roles"].label_from_instance = lambda g: roles.role_label(g.name)


def managed_permissions():
    return (
        Permission.objects.filter(content_type__app_label__in=MANAGED_APP_LABELS)
        .exclude(codename__in=FORBIDDEN_CODENAMES)
        .exclude(codename__startswith="delete_")
        .select_related("content_type")
        .order_by("content_type__app_label", "codename")
    )


class RolePermissionsForm(forms.Form):
    permissions = forms.ModelMultipleChoiceField(
        label="Quyền", queryset=Permission.objects.none(), widget=forms.CheckboxSelectMultiple, required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["permissions"].queryset = managed_permissions()
        self.fields["permissions"].label_from_instance = lambda p: (
            f"{p.content_type.app_label}.{p.codename} – {p.name}"
        )


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["code", "name", "parent"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Department.objects.filter(is_active=True)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = qs.order_by("name")

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()
