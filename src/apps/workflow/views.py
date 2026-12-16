"""Thin workflow views. Every state change calls `engine.perform_transition`."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views import View

from apps.core.access_log import record_out_of_scope
from apps.core.exceptions import BusinessRuleViolation
from apps.core.permissions import PermissionRequiredMixin
from apps.core.request_meta import RequestMeta
from apps.policies import selectors as policy_selectors
from apps.policies.models import PolicyVersion

from . import engine, selectors, services
from .forms import CommentForm, ReasonForm, SubmitApprovalForm, SubmitReviewForm
from .models import ApprovalRequest, ReviewAssignment


def _meta(request):
    return RequestMeta.from_request(request)


def _scoped_or_404(request, queryset, model, pk, resource_type):
    obj = queryset.filter(pk=pk).first()
    if obj is None:
        if model.objects.filter(pk=pk).exists():
            record_out_of_scope(request, resource_type, pk)
        raise Http404
    return obj


# ---------------------------------------------------------------- reviewer


class ReviewListView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.perform_review",)

    def get(self, request):
        return render(
            request, "workflow/review_list.html", {"assignments": selectors.assignments_for(request.user)}
        )


class ReviewDetailView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.perform_review",)

    def get(self, request, pk):
        assignment = _scoped_or_404(
            request,
            ReviewAssignment.objects.filter(reviewer=request.user).select_related(
                "review_request__version__policy", "review_request__requested_by"
            ),
            ReviewAssignment,
            pk,
            "review_assignment",
        )
        review = assignment.review_request
        version = review.version
        return render(
            request,
            "workflow/review_detail.html",
            {
                "assignment": assignment,
                "review": review,
                "version": version,
                "policy": version.policy,
                "comments": review.comments.select_related("author"),
                "open": assignment.status == "PENDING" and review.status == "OPEN",
                "reason_form": ReasonForm(),
                "comment_form": CommentForm(),
            },
        )


class ReviewActionView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.perform_review",)
    http_method_names = ["post"]
    ACTIONS = {"complete", "request-revision", "comment"}

    def post(self, request, pk, action):
        if action not in self.ACTIONS:
            raise Http404
        assignment = _scoped_or_404(
            request,
            ReviewAssignment.objects.filter(reviewer=request.user).select_related("review_request"),
            ReviewAssignment,
            pk,
            "review_assignment",
        )
        meta = _meta(request)
        version_id = assignment.review_request.version_id
        try:
            if action == "comment":
                form = CommentForm(request.POST)
                if not form.is_valid():
                    raise BusinessRuleViolation("VALIDATION_ERROR", "Nhận xét bắt buộc, tối đa 4000 ký tự.")
                services.add_review_comment(
                    request.user,
                    assignment,
                    form.cleaned_data["body"],
                    form.cleaned_data["section_ref"],
                    meta=meta,
                )
                messages.success(request, "Đã thêm nhận xét.")
            else:
                form = ReasonForm(request.POST)
                data = form.cleaned_data if form.is_valid() else {"comment": "", "section_ref": ""}
                engine.perform_transition(
                    version_id=version_id,
                    action="complete_review" if action == "complete" else "request_revision",
                    actor=request.user,
                    meta=meta,
                    comment=data["comment"],
                    section_ref=data["section_ref"],
                )
                messages.success(request, "Đã ghi nhận kết quả thẩm định.")
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        return redirect("workflow:review_detail", pk=pk)


# ---------------------------------------------------------------- approver


class ApprovalListView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.approve_version",)

    def get(self, request):
        return render(
            request, "workflow/approval_list.html", {"approvals": selectors.approvals_for(request.user)}
        )


class ApprovalDetailView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.approve_version",)

    def get(self, request, pk):
        approval = _scoped_or_404(
            request,
            ApprovalRequest.objects.filter(approver=request.user).select_related("version__policy"),
            ApprovalRequest,
            pk,
            "approval_request",
        )
        version = approval.version
        return render(
            request,
            "workflow/approval_detail.html",
            {
                "approval": approval,
                "version": version,
                "policy": version.policy,
                "history": selectors.history(version),
                "open": approval.status == "PENDING",
                "reason_form": ReasonForm(),
            },
        )


class ApprovalActionView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.approve_version",)
    http_method_names = ["post"]

    def post(self, request, pk, action):
        if action not in ("approve", "reject"):
            raise Http404
        approval = _scoped_or_404(
            request,
            ApprovalRequest.objects.filter(approver=request.user),
            ApprovalRequest,
            pk,
            "approval_request",
        )
        form = ReasonForm(request.POST)
        data = form.cleaned_data if form.is_valid() else {"comment": ""}
        try:
            engine.perform_transition(
                version_id=approval.version_id,
                action=action,
                actor=request.user,
                meta=_meta(request),
                comment=data["comment"],
            )
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, "Đã phê duyệt." if action == "approve" else "Đã từ chối phê duyệt.")
        return redirect("workflow:approval_detail", pk=pk)


# ---------------------------------------------------------------- author actions


class VersionTransitionView(PermissionRequiredMixin, View):
    """POST /versions/<id>/workflow/<slug>/ for the author-side transitions."""

    any_permissions = (
        "workflow.submit_for_review",
        "workflow.submit_for_approval",
        "policies.change_policyversion",
        "workflow.publish_version",
        "workflow.archive_policy",
    )
    http_method_names = ["post"]
    SLUGS = {
        "submit-review": "submit_review",
        "recall-review": "recall_review",
        "reopen-reviewed": "reopen_reviewed",
        "submit-approval": "submit_approval",
        "reopen": "reopen",
        "discard": "discard",
        "cancel-approved": "cancel_approved",
        "archive": "archive",
    }

    def post(self, request, pk, slug):
        action = self.SLUGS.get(slug)
        if action is None:
            raise Http404
        version = _scoped_or_404(
            request, policy_selectors.visible_versions(request.user), PolicyVersion, pk, "policy_version"
        )
        spec = engine.TRANSITIONS[action]
        if not request.user.has_perm(spec.permission):
            raise PermissionDenied
        payload = {}
        if action == "submit_review":
            form = SubmitReviewForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Chọn ít nhất một người thẩm định hợp lệ.")
                return redirect("policies:version_detail", pk=version.pk)
            payload["reviewers"] = list(form.cleaned_data["reviewers"])
        elif action == "submit_approval":
            form = SubmitApprovalForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Chọn người phê duyệt hợp lệ.")
                return redirect("policies:version_detail", pk=version.pk)
            payload["approver"] = form.cleaned_data["approver"]
        else:
            form = ReasonForm(request.POST)
            payload["comment"] = form.cleaned_data["comment"] if form.is_valid() else ""
        try:
            engine.perform_transition(
                version_id=version.pk, action=action, actor=request.user, meta=_meta(request), **payload
            )
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, f"Đã thực hiện: {spec.label}.")
        return redirect("policies:version_detail", pk=version.pk)


def version_workflow_context(user, version):
    """Context for the workflow panel on the version page."""
    available = engine.available_actions(user, version)
    actions = [a for a in available if a.role in ("author", "any")]
    publication = getattr(version, "publication", None) if hasattr(version, "publication") else None
    return {
        "can_publish": any(a.action == "publish" for a in available),
        "can_withdraw": any(a.action == "withdraw" for a in available),
        "publication_link": publication.pk
        if publication is not None
        and (
            user.has_perm("distribution.view_ack_status")
            and (
                user.has_perm("policies.view_all_policies")
                or user.pk == version.policy.owner_id
                or user.has_perm("policies.manage_any_policy")
            )
        )
        else None,
        "workflow_actions": actions,
        "action_slugs": {v: k for k, v in VersionTransitionView.SLUGS.items()},
        "submit_review_form": SubmitReviewForm()
        if any(a.action == "submit_review" for a in actions)
        else None,
        "submit_approval_form": SubmitApprovalForm()
        if any(a.action == "submit_approval" for a in actions)
        else None,
        "reason_form": ReasonForm(),
        "history": selectors.history(version) if selectors.can_see_history(user, version) else None,
    }
