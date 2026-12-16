from django import forms
from django.utils import timezone

from apps.policies import selectors

from .models import Outcome


class AssignTaskForm(forms.Form):
    assignee = forms.ModelChoiceField(label="Người được giao", queryset=selectors.User.objects.none())
    due_date = forms.DateField(label="Hạn hoàn thành", widget=forms.DateInput(attrs={"type": "date"}))
    note = forms.CharField(label="Ghi chú", max_length=500, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.db.models import Q

        users = selectors.User.objects.filter(
            Q(pk__in=selectors.users_with_perm("policies", "change_policyversion").values("pk"))
            | Q(pk__in=selectors.users_with_perm("workflow", "perform_review").values("pk"))
        ).order_by("username")
        self.fields["assignee"].queryset = users
        self.fields["assignee"].label_from_instance = lambda u: f"{u.full_name} ({u.username})"

    def clean_due_date(self):
        value = self.cleaned_data["due_date"]
        if value < timezone.localdate():
            raise forms.ValidationError("Hạn hoàn thành không được ở quá khứ.")
        return value


class ResultForm(forms.Form):
    outcome = forms.ChoiceField(label="Kết quả", choices=Outcome.choices)
    comments = forms.CharField(label="Nhận xét", max_length=4000, widget=forms.Textarea(attrs={"rows": 4}))


class CancelTaskForm(forms.Form):
    reason = forms.CharField(label="Lý do hủy", max_length=500)


class WithdrawForm(forms.Form):
    comment = forms.CharField(
        label="Lý do thu hồi", max_length=4000, widget=forms.Textarea(attrs={"rows": 3})
    )
    decision_number = forms.CharField(label="Số quyết định", max_length=50)
    decision_date = forms.DateField(label="Ngày quyết định", widget=forms.DateInput(attrs={"type": "date"}))
    confirm_code = forms.CharField(label="Nhập lại mã chính sách để xác nhận", max_length=50)
