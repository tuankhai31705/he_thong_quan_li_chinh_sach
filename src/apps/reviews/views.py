"""Thin views for periodic review, tasks and withdrawal (Module 06)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views import View

from apps.core.access_log import record_out_of_scope
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import PermissionRequiredMixin
from apps.core.request_meta import RequestMeta
from apps.policies import selectors as policy_selectors
from apps.policies import services as policy_services
from apps.policies.forms import NewVersionForm
from apps.policies.models import Policy, PolicyVersion
from apps.workflow import engine

from . import services
from .forms import AssignTaskForm, CancelTaskForm, ResultForm, WithdrawForm
from .models import Outcome, PolicyReviewTask, PolicyWithdrawal, TaskStatus


def _meta(request):
    return RequestMeta.from_request(request)


def _violation(request, exc, back):
    """Map a business error: 403 for permission problems, a message for the rest.

    `back` is a (url_name, *args) tuple for the page to return to.
    """
    if exc.code in (ErrorCode.PERMISSION_DENIED, ErrorCode.SOD_VIOLATION):
        raise PermissionDenied from exc
    messages.error(request, exc.message)
    return redirect(*back)


def _get_task(request, pk) -> PolicyReviewTask:
    task = (
        PolicyReviewTask.objects.select_related("policy", "assigned_to", "assigned_by", "version")
        .filter(pk=pk)
        .first()
    )
    if task is None:
        raise Http404
    if not services.task_visible_to(request.user, task):
        record_out_of_scope(request, "review_task", pk)
        raise Http404
    return task


class ScheduleView(PermissionRequiredMixin, View):
    required_permissions = ("reviews.view_review_schedule",)

    def get(self, request):
        return render(
            request,
            "reviews/schedule.html",
            {
                "due_soon": services.due_soon(request.user),
                "overdue": services.overdue(request.user),
                "tasks": services.my_tasks(request.user),
                "warning_days": services.warning_days(),
            },
        )


class TaskDetailView(PermissionRequiredMixin, View):
    required_permissions = ("reviews.view_review_schedule",)

    def get(self, request, pk):
        task = _get_task(request, pk)
        result = getattr(task, "result", None) if hasattr(task, "result") else None
        new_version = None
        if result is not None:
            new_version = PolicyVersion.objects.filter(review_result=result).first()
        can_create = (
            result is not None
            and result.outcome == Outcome.UPDATE_REQUIRED
            and new_version is None
            and request.user.has_perm("policies.add_policyversion")
            and request.user.pk in (task.policy.owner_id, task.policy.created_by_id)
        )
        is_open = task.status == TaskStatus.OPEN
        return render(
            request,
            "reviews/task_detail.html",
            {
                "task": task,
                "result": result,
                "new_version": new_version,
                "can_record": is_open and request.user.pk == task.assigned_to_id,
                "can_cancel": is_open
                and (
                    request.user.pk in (task.assigned_by_id, task.policy.owner_id)
                    or request.user.has_perm("policies.manage_any_policy")
                ),
                "can_create_version": can_create,
                "result_form": ResultForm(),
                "cancel_form": CancelTaskForm(),
                "version_form": NewVersionForm(
                    initial={
                        "change_type": "MINOR",
                        "change_reason": result.comments[:2000] if result else "",
                    }
                ),
            },
        )


class TaskResultView(PermissionRequiredMixin, View):
    required_permissions = ("reviews.view_review_schedule",)
    http_method_names = ["post"]

    def post(self, request, pk):
        task = _get_task(request, pk)
        form = ResultForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Chọn kết quả và nhập nhận xét.")
            return redirect("reviews:task_detail", pk=pk)
        try:
            services.record_result(
                request.user,
                task,
                form.cleaned_data["outcome"],
                form.cleaned_data["comments"],
                meta=_meta(request),
            )
        except BusinessRuleViolation as exc:
            return _violation(request, exc, ("reviews:task_detail", pk))
        messages.success(request, "Đã ghi nhận kết quả rà soát.")
        return redirect("reviews:task_detail", pk=pk)


class TaskCancelView(PermissionRequiredMixin, View):
    required_permissions = ("reviews.view_review_schedule",)
    http_method_names = ["post"]

    def post(self, request, pk):
        task = _get_task(request, pk)
        form = CancelTaskForm(request.POST)
        reason = form.cleaned_data["reason"] if form.is_valid() else ""
        try:
            services.cancel_task(request.user, task, reason, meta=_meta(request))
        except BusinessRuleViolation as exc:
            return _violation(request, exc, ("reviews:task_detail", pk))
        messages.success(request, "Đã hủy nhiệm vụ rà soát.")
        return redirect("reviews:task_detail", pk=pk)


class TaskNewVersionView(PermissionRequiredMixin, View):
    required_permissions = ("policies.add_policyversion",)
    http_method_names = ["post"]

    def post(self, request, pk):
        task = _get_task(request, pk)
        result = getattr(task, "result", None) if hasattr(task, "result") else None
        if result is None:
            raise Http404
        form = NewVersionForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Nhập loại thay đổi và lý do hợp lệ.")
            return redirect("reviews:task_detail", pk=pk)
        try:
            version = policy_services.create_new_version(
                request.user,
                task.policy,
                form.cleaned_data["change_type"],
                form.cleaned_data["change_reason"],
                review_result=result,
                meta=_meta(request),
            )
        except BusinessRuleViolation as exc:
            return _violation(request, exc, ("reviews:task_detail", pk))
        messages.success(request, f"Đã tạo bản nháp {version.label} từ kết quả rà soát.")
        return redirect("policies:version_detail", pk=version.pk)


class AssignTaskView(PermissionRequiredMixin, View):
    required_permissions = ("reviews.add_policyreviewtask",)

    def _policy(self, request, pk):
        policy = policy_selectors.get_visible_policy(request.user, pk)
        if policy is None:
            if Policy.objects.filter(pk=pk).exists():
                record_out_of_scope(request, "policy", pk)
            raise Http404
        return policy

    def get(self, request, pk):
        policy = self._policy(request, pk)
        return render(request, "reviews/assign.html", {"policy": policy, "form": AssignTaskForm()})

    def post(self, request, pk):
        policy = self._policy(request, pk)
        form = AssignTaskForm(request.POST)
        if form.is_valid():
            try:
                task = services.assign_review_task(
                    request.user,
                    policy,
                    form.cleaned_data["assignee"],
                    form.cleaned_data["due_date"],
                    form.cleaned_data["note"],
                    meta=_meta(request),
                )
            except BusinessRuleViolation as exc:
                if exc.code == ErrorCode.PERMISSION_DENIED:
                    raise PermissionDenied from exc
                messages.error(request, exc.message)
            else:
                messages.success(request, "Đã giao nhiệm vụ rà soát.")
                return redirect("reviews:task_detail", pk=task.pk)
        return render(request, "reviews/assign.html", {"policy": policy, "form": form})


class WithdrawView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.withdraw_policy",)

    def _version(self, request, pk):
        version = policy_selectors.get_visible_version(request.user, pk)
        if version is None:
            if PolicyVersion.objects.filter(pk=pk).exists():
                record_out_of_scope(request, "policy_version", pk)
            raise Http404
        return version

    def get(self, request, pk):
        version = self._version(request, pk)
        return render(request, "reviews/withdraw.html", {"version": version, "form": WithdrawForm()})

    def post(self, request, pk):
        version = self._version(request, pk)
        form = WithdrawForm(request.POST)
        if form.is_valid():
            try:
                engine.perform_transition(
                    version_id=version.pk,
                    action="withdraw",
                    actor=request.user,
                    meta=_meta(request),
                    **form.cleaned_data,
                )
            except BusinessRuleViolation as exc:
                if exc.code in (ErrorCode.PERMISSION_DENIED, ErrorCode.SOD_VIOLATION):
                    raise PermissionDenied from exc
                messages.error(request, exc.message)
            else:
                messages.success(request, "Đã thu hồi chính sách.")
                return redirect("policies:version_detail", pk=version.pk)
        return render(request, "reviews/withdraw.html", {"version": version, "form": form})


class WithdrawalListView(PermissionRequiredMixin, View):
    any_permissions = ("workflow.withdraw_policy", "policies.view_all_policies")

    def get(self, request):
        withdrawals = PolicyWithdrawal.objects.select_related("policy", "version", "withdrawn_by")
        return render(request, "reviews/withdrawals.html", {"withdrawals": withdrawals})
