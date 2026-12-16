from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.accounts.models import Department

from .models import TargetType

User = get_user_model()


class TargetsForm(forms.Form):
    """Audience selection shared by the publish and add-recipients screens."""

    distribute_all = forms.BooleanField(label="Toàn tổ chức", required=False)
    departments = forms.ModelMultipleChoiceField(
        label="Phòng ban",
        queryset=Department.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    roles = forms.ModelMultipleChoiceField(
        label="Vai trò", queryset=Group.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )
    users = forms.ModelMultipleChoiceField(
        label="Cá nhân", queryset=User.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["departments"].queryset = Department.objects.filter(is_active=True).order_by("name")
        self.fields["roles"].queryset = Group.objects.order_by("name")
        self.fields["users"].queryset = User.objects.filter(is_active=True, is_system=False).order_by(
            "username"
        )
        self.fields["users"].label_from_instance = lambda u: f"{u.full_name} ({u.username})"

    def specs(self) -> list[dict]:
        data = self.cleaned_data
        specs = []
        if data.get("distribute_all"):
            specs.append({"type": TargetType.ALL})
        specs += [{"type": TargetType.DEPARTMENT, "department": d} for d in data.get("departments", [])]
        specs += [{"type": TargetType.ROLE, "group": g} for g in data.get("roles", [])]
        specs += [{"type": TargetType.USER, "user": u} for u in data.get("users", [])]
        return specs


class PublishForm(TargetsForm):
    effective_date = forms.DateField(
        label="Ngày hiệu lực", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    ack_due_date = forms.DateField(
        label="Hạn xác nhận (tùy chọn)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    note = forms.CharField(
        label="Ghi chú ban hành", required=False, max_length=2000, widget=forms.Textarea(attrs={"rows": 2})
    )


class AckForm(forms.Form):
    confirm = forms.BooleanField(label="Tôi đã đọc và tiếp nhận nội dung chính sách này", required=True)
