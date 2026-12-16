from django import forms

from apps.policies import selectors


class UserLabelMixin:
    @staticmethod
    def label(user):
        return f"{user.full_name} ({user.username})"


class SubmitReviewForm(UserLabelMixin, forms.Form):
    reviewers = forms.ModelMultipleChoiceField(
        label="Người thẩm định", queryset=selectors.User.objects.none(), widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reviewers"].queryset = selectors.users_with_perm("workflow", "perform_review")
        self.fields["reviewers"].label_from_instance = self.label


class SubmitApprovalForm(UserLabelMixin, forms.Form):
    approver = forms.ModelChoiceField(label="Người phê duyệt", queryset=selectors.User.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["approver"].queryset = selectors.users_with_perm("workflow", "approve_version")
        self.fields["approver"].label_from_instance = self.label


class ReasonForm(forms.Form):
    comment = forms.CharField(
        label="Lý do / ý kiến", max_length=4000, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    section_ref = forms.CharField(label="Mục liên quan", max_length=100, required=False)


class CommentForm(forms.Form):
    body = forms.CharField(label="Nhận xét", max_length=4000, widget=forms.Textarea(attrs={"rows": 3}))
    section_ref = forms.CharField(label="Mục liên quan (tùy chọn)", max_length=100, required=False)
