"""Policy forms. No form exposes `status`, hashes, or approval fields (AGENTS §2)."""

from django import forms

from apps.accounts.models import Department

from . import selectors
from .models import Classification, PolicyCategory, policy_code_validator

CYCLE_CHOICES = [(3, "3 tháng"), (6, "6 tháng"), (12, "12 tháng"), (24, "24 tháng")]
MAX_TITLE = 255


class ScopeMixin:
    def _scope_fields(self):
        self.fields["owner_department"] = forms.ModelChoiceField(
            label="Phòng ban phụ trách", queryset=Department.objects.filter(is_active=True).order_by("name")
        )
        self.fields["applies_to_all"] = forms.BooleanField(label="Áp dụng toàn tổ chức", required=False)
        self.fields["scope_departments"] = forms.ModelMultipleChoiceField(
            label="Phòng ban áp dụng",
            queryset=Department.objects.filter(is_active=True).order_by("name"),
            widget=forms.CheckboxSelectMultiple,
            required=False,
        )
        self.fields["review_cycle_months"] = forms.TypedChoiceField(
            label="Chu kỳ rà soát", choices=CYCLE_CHOICES, coerce=int, initial=12
        )

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("applies_to_all") and not cleaned.get("scope_departments") and not self.errors:
            self.add_error("scope_departments", "Chọn ít nhất một phòng ban hoặc áp dụng toàn tổ chức.")
        return cleaned


class ContentFieldsMixin:
    def _content_fields(self):
        self.fields["title"] = forms.CharField(label="Tên chính sách", max_length=MAX_TITLE)
        self.fields["classification"] = forms.ChoiceField(
            label="Mức phân loại", choices=Classification.choices, initial=Classification.INTERNAL
        )
        self.fields["purpose"] = forms.CharField(label="Mục đích", widget=forms.Textarea(attrs={"rows": 3}))
        self.fields["scope_text"] = forms.CharField(
            label="Phạm vi áp dụng (mô tả)", widget=forms.Textarea(attrs={"rows": 3})
        )
        self.fields["content"] = forms.CharField(
            label="Nội dung (Markdown)", max_length=500_000, widget=forms.Textarea(attrs={"rows": 18})
        )


class PolicyCreateForm(ScopeMixin, ContentFieldsMixin, forms.Form):
    code = forms.CharField(label="Mã chính sách (POL-123)", max_length=20, validators=[policy_code_validator])
    category = forms.ModelChoiceField(label="Danh mục", queryset=PolicyCategory.objects.none())

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = selectors.active_categories()
        self._scope_fields()
        self._content_fields()
        if user is not None and user.department_id and not self.is_bound:
            self.fields["owner_department"].initial = user.department_id
        self.order_fields(
            [
                "code",
                "title",
                "category",
                "classification",
                "owner_department",
                "applies_to_all",
                "scope_departments",
                "review_cycle_months",
                "purpose",
                "scope_text",
                "content",
            ]
        )

    def clean_code(self):
        from .models import Policy

        code = self.cleaned_data["code"].strip().upper()
        policy_code_validator(code)
        if Policy.objects.filter(code=code).exists():
            raise forms.ValidationError("Mã chính sách đã tồn tại.")
        return code


class VersionEditForm(ContentFieldsMixin, forms.Form):
    lock_version = forms.IntegerField(widget=forms.HiddenInput, min_value=1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._content_fields()
        self.order_fields(["title", "classification", "purpose", "scope_text", "content", "lock_version"])


class MetadataForm(ScopeMixin, forms.Form):
    category = forms.ModelChoiceField(label="Danh mục", queryset=PolicyCategory.objects.none())
    owner = forms.ModelChoiceField(label="Người phụ trách", queryset=selectors.User.objects.none())

    def __init__(self, *args, policy=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._scope_fields()
        cats = selectors.active_categories()
        if policy is not None:
            cats = (cats | PolicyCategory.objects.filter(pk=policy.category_id)).distinct()
        self.fields["category"].queryset = cats
        self.fields["owner"].queryset = selectors.eligible_owners(policy.owner_id if policy else None)
        self.fields["owner"].label_from_instance = lambda u: f"{u.full_name} ({u.username})"
        self.order_fields(
            [
                "category",
                "owner",
                "owner_department",
                "applies_to_all",
                "scope_departments",
                "review_cycle_months",
            ]
        )


class CategoryForm(forms.ModelForm):
    class Meta:
        model = PolicyCategory
        fields = ["code", "name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()


class AttachmentUploadForm(forms.Form):
    file = forms.FileField(label="Tệp PDF hoặc DOCX (tối đa 10 MB)", allow_empty_file=True)


class PolicyFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100)
    category = forms.CharField(required=False, max_length=20)
    status = forms.CharField(required=False, max_length=20)
    department = forms.CharField(required=False, max_length=20)
    classification = forms.CharField(required=False, max_length=20)
    sort = forms.CharField(required=False, max_length=20)


class NewVersionForm(forms.Form):
    change_type = forms.ChoiceField(
        label="Loại thay đổi",
        choices=[("MINOR", "Điều chỉnh nhỏ (x.y → x.y+1)"), ("MAJOR", "Thay đổi lớn (x.y → x+1.0)")],
    )
    change_reason = forms.CharField(
        label="Lý do thay đổi", max_length=2000, widget=forms.Textarea(attrs={"rows": 4})
    )
