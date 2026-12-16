from django import forms

from .models import Category, Result


class AuditFilterForm(forms.Form):
    date_from = forms.DateField(
        label="Từ ngày", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label="Đến ngày", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    actor = forms.CharField(label="Người thực hiện", required=False, max_length=150)
    category = forms.ChoiceField(label="Nhóm", required=False, choices=[("", "Mọi nhóm"), *Category.choices])
    action = forms.CharField(label="Hành động", required=False, max_length=50)
    resource_type = forms.CharField(label="Loại tài nguyên", required=False, max_length=50)
    resource_id = forms.CharField(label="Mã tài nguyên", required=False, max_length=64)
    policy_version = forms.IntegerField(label="Mã phiên bản", required=False, min_value=1)
    result = forms.ChoiceField(
        label="Kết quả", required=False, choices=[("", "Mọi kết quả"), *Result.choices]
    )

    def clean(self):
        data = super().clean()
        if data.get("date_from") and data.get("date_to") and data["date_from"] > data["date_to"]:
            raise forms.ValidationError("Khoảng thời gian không hợp lệ: 'Từ ngày' sau 'Đến ngày'.")
        return data
