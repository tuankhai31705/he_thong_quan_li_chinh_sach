from django import forms

from apps.policies.models import VersionStatus


class VersionsFilterForm(forms.Form):
    code = forms.CharField(label="Mã chính sách", required=False, max_length=50)
    status = forms.ChoiceField(
        label="Trạng thái", required=False, choices=[("", "Mọi trạng thái"), *VersionStatus.choices]
    )
    date_from = forms.DateField(
        label="Tạo từ ngày", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label="Đến ngày", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
