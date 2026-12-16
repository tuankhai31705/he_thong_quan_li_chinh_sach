"""Thin policy views; rules live in services.py, scoping in selectors.py."""

import hashlib

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView

from apps.accounts.models import Department
from apps.audit.models import Category, Result
from apps.audit.services import record_event
from apps.core.access_log import record_out_of_scope
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import PermissionRequiredMixin
from apps.core.request_meta import RequestMeta
from apps.integrity import services as integrity_services
from apps.workflow.views import version_workflow_context

from . import diff, selectors, services
from .forms import (
    AttachmentUploadForm,
    CategoryForm,
    MetadataForm,
    NewVersionForm,
    PolicyCreateForm,
    PolicyFilterForm,
    VersionEditForm,
)
from .models import (
    IN_PROGRESS_STATUSES,
    Classification,
    Policy,
    PolicyAttachment,
    PolicyCategory,
    PolicyStatus,
    PolicyVersion,
)
from .rendering import render_markdown


def _meta(request):
    return RequestMeta.from_request(request)


def _out_of_scope(request, model, pk, resource_type):
    """404 for anything the user may not see; audit it when the object really exists."""
    if model.objects.filter(pk=pk).exists():
        record_out_of_scope(request, resource_type, pk)
    raise Http404


def _apply_validation_error(form, exc: ValidationError) -> None:
    if hasattr(exc, "error_dict"):
        for field, errors in exc.error_dict.items():
            form.add_error(field if field in form.fields else None, errors)
    else:
        form.add_error(None, exc)


# ---------------------------------------------------------------- list / create / detail


class PolicyListView(PermissionRequiredMixin, View):
    required_permissions = ()

    def get(self, request):
        form = PolicyFilterForm(request.GET)
        filters = form.cleaned_data if form.is_valid() else {}
        filters = {k: (v or "").strip() for k, v in filters.items()}
        qs = selectors.policy_list(request.user, **filters)
        page = Paginator(qs, 25).get_page(request.GET.get("page"))
        return render(
            request,
            "policies/policy_list.html",
            {
                "page": page,
                "filters": {k: v for k, v in filters.items() if v},
                "filter_values": filters,
                "categories": PolicyCategory.objects.order_by("name"),
                "departments": Department.objects.order_by("name"),
                "statuses": PolicyStatus.choices,
                "classifications": Classification.choices,
                "can_create": request.user.has_perm("policies.add_policy"),
            },
        )


class PolicyCreateView(PermissionRequiredMixin, View):
    required_permissions = ("policies.add_policy",)

    def get(self, request):
        return render(request, "policies/policy_form.html", {"form": PolicyCreateForm(user=request.user)})

    def post(self, request):
        form = PolicyCreateForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                version = services.create_policy(request.user, form.cleaned_data, meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, f"Đã tạo chính sách {version.policy.code} (bản nháp 1.0).")
                return redirect("policies:detail", pk=version.policy_id)
        return render(request, "policies/policy_form.html", {"form": form})


class PolicyDetailView(PermissionRequiredMixin, View):
    required_permissions = ()

    def get(self, request, pk):
        policy = selectors.get_visible_policy(request.user, pk)
        if policy is None:
            _out_of_scope(request, Policy, pk, "policy")
        versions = list(selectors.versions_of(request.user, policy))
        shown = next((v for v in versions if v.pk == policy.current_version_id), None) or (
            versions[0] if versions else None
        )
        draft = next((v for v in versions if v.is_editable), None)
        can_edit = bool(
            draft
            and request.user.has_perm("policies.change_policyversion")
            and selectors.is_author_or_owner(request.user, draft)
        )
        can_meta = (
            policy.owner_id == request.user.pk and request.user.has_perm("policies.change_policy_metadata")
        ) or request.user.has_perm("policies.manage_any_policy")
        return render(
            request,
            "policies/policy_detail.html",
            {
                "policy": policy,
                "versions": versions,
                "shown": shown,
                "draft": draft,
                "can_edit": can_edit,
                "can_meta": can_meta,
                "can_new_version": can_create_version(request.user, policy),
                "can_assign_review": policy.status == "ACTIVE"
                and request.user.has_perm("reviews.add_policyreviewtask")
                and (
                    policy.owner_id == request.user.pk or request.user.has_perm("policies.manage_any_policy")
                ),
                "integrity_findings": [f for v in versions for f in integrity_services.open_findings(v)],
                "scope_departments": policy.scope_departments.order_by("name"),
                "activity": selectors.policy_activity(policy)
                if selectors.can_see_activity(request.user, policy)
                else None,
            },
        )


def can_create_version(user, policy) -> bool:
    """UI hint mirroring `services.create_new_version` (the service re-checks everything)."""
    if not user.has_perm("policies.add_policyversion"):
        return False
    if user.pk not in (policy.owner_id, policy.created_by_id) and not user.has_perm(
        "policies.manage_any_policy"
    ):
        return False
    if policy.status in ("WITHDRAWN", "ARCHIVED"):
        return False
    return not policy.versions.filter(status__in=IN_PROGRESS_STATUSES).exists()


class NewVersionView(PermissionRequiredMixin, View):
    required_permissions = ("policies.add_policyversion",)

    def _policy(self, request, pk):
        policy = selectors.get_visible_policy(request.user, pk)
        if policy is None:
            _out_of_scope(request, Policy, pk, "policy")
        return policy

    def get(self, request, pk):
        policy = self._policy(request, pk)
        return render(request, "policies/new_version.html", {"policy": policy, "form": NewVersionForm()})

    def post(self, request, pk):
        policy = self._policy(request, pk)
        form = NewVersionForm(request.POST)
        if form.is_valid():
            try:
                version = services.create_new_version(
                    request.user,
                    policy,
                    form.cleaned_data["change_type"],
                    form.cleaned_data["change_reason"],
                    meta=_meta(request),
                )
            except BusinessRuleViolation as exc:
                if exc.code == ErrorCode.PERMISSION_DENIED:
                    raise PermissionDenied from exc
                messages.error(request, exc.message)
            else:
                messages.success(request, f"Đã tạo bản nháp {version.label} từ phiên bản hiện hành.")
                return redirect("policies:version_detail", pk=version.pk)
        return render(request, "policies/new_version.html", {"policy": policy, "form": form})


class CompareView(PermissionRequiredMixin, View):
    required_permissions = ()

    def get(self, request, pk):
        policy = selectors.get_visible_policy(request.user, pk)
        if policy is None:
            _out_of_scope(request, Policy, pk, "policy")
        visible = selectors.visible_versions(request.user).filter(policy=policy)
        ids = [request.GET.get("a", ""), request.GET.get("b", "")]
        if not all(i.isdigit() for i in ids):
            raise Http404
        found = {
            v.pk: v for v in visible.filter(pk__in=[int(i) for i in ids]).prefetch_related("attachments")
        }
        if len(set(ids)) == 1 or len(found) != len({int(i) for i in ids}):
            raise Http404
        old, new = sorted((found[int(i)] for i in ids), key=lambda v: (v.major, v.minor))
        return render(
            request,
            "policies/compare.html",
            {
                "policy": policy,
                "old": old,
                "new": new,
                "meta_rows": diff.metadata_diff(old, new),
                "body": diff.line_diff(old.content, new.content),
            },
        )


class PolicyMetadataView(PermissionRequiredMixin, View):
    any_permissions = ("policies.change_policy_metadata", "policies.manage_any_policy")

    def _policy(self, pk):
        return get_object_or_404(
            Policy.objects.select_related("category", "owner", "owner_department"), pk=pk
        )

    def _guard(self, request, policy):
        owner_ok = policy.owner_id == request.user.pk and request.user.has_perm(
            "policies.change_policy_metadata"
        )
        if not (owner_ok or request.user.has_perm("policies.manage_any_policy")):
            raise PermissionDenied

    def get(self, request, pk):
        policy = self._policy(pk)
        self._guard(request, policy)
        initial = {
            "category": policy.category_id,
            "owner": policy.owner_id,
            "owner_department": policy.owner_department_id,
            "applies_to_all": policy.applies_to_all,
            "review_cycle_months": policy.review_cycle_months,
            "scope_departments": list(policy.scope_departments.all()),
        }
        return render(
            request,
            "policies/policy_metadata.html",
            {"form": MetadataForm(initial=initial, policy=policy), "policy": policy},
        )

    def post(self, request, pk):
        policy = self._policy(pk)
        self._guard(request, policy)
        form = MetadataForm(request.POST, policy=policy)
        if form.is_valid():
            try:
                services.update_policy_metadata(request.user, policy, form.cleaned_data, meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Đã cập nhật thông tin chung của chính sách.")
                return redirect("policies:detail", pk=policy.pk)
        return render(request, "policies/policy_metadata.html", {"form": form, "policy": policy})


# ---------------------------------------------------------------- versions


class VersionDetailView(PermissionRequiredMixin, View):
    required_permissions = ()

    def get(self, request, pk):
        version = selectors.get_visible_version(request.user, pk)
        if version is None:
            _out_of_scope(request, PolicyVersion, pk, "policy_version")
        can_edit = (
            version.is_editable
            and request.user.has_perm("policies.change_policyversion")
            and selectors.is_author_or_owner(request.user, version)
        )
        return render(
            request,
            "policies/version_detail.html",
            {
                "version": version,
                "policy": version.policy,
                "attachments": version.attachments.select_related("file"),
                "can_edit": can_edit,
                "can_verify": request.user.has_perm("policies.verify_integrity"),
                "integrity_findings": integrity_services.open_findings(version),
                "upload_form": AttachmentUploadForm(),
                **version_workflow_context(request.user, version),
            },
        )


class VersionEditView(PermissionRequiredMixin, View):
    required_permissions = ("policies.change_policyversion",)

    def _version(self, request, pk):
        version = get_object_or_404(PolicyVersion.objects.select_related("policy"), pk=pk)
        if not selectors.is_author_or_owner(request.user, version):
            raise PermissionDenied
        return version

    def get(self, request, pk):
        version = self._version(request, pk)
        if not version.is_editable:
            messages.error(request, "Phiên bản đã nộp thẩm định nên không thể sửa nội dung.")
            return redirect("policies:version_detail", pk=version.pk)
        initial = {
            f: getattr(version, f) for f in ("title", "classification", "purpose", "scope_text", "content")
        }
        initial["lock_version"] = version.lock_version
        return render(
            request,
            "policies/version_form.html",
            {"form": VersionEditForm(initial=initial), "version": version},
        )

    def post(self, request, pk):
        version = self._version(request, pk)
        form = VersionEditForm(request.POST)
        if form.is_valid():
            data = dict(form.cleaned_data)
            lock_version = data.pop("lock_version")
            try:
                services.save_draft(request.user, version, data, lock_version, meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Đã lưu bản nháp.")
                return redirect("policies:version_detail", pk=version.pk)
        return render(request, "policies/version_form.html", {"form": form, "version": version})


@method_decorator(never_cache, name="dispatch")
class MarkdownPreviewView(PermissionRequiredMixin, View):
    any_permissions = ("policies.add_policy", "policies.change_policyversion")
    http_method_names = ["post"]

    def post(self, request):
        html = render_markdown(request.POST.get("text", ""))
        return HttpResponse(html, content_type="text/html; charset=utf-8")


# ---------------------------------------------------------------- attachments


class AttachmentUploadView(PermissionRequiredMixin, View):
    required_permissions = ("policies.change_policyversion",)
    http_method_names = ["post"]

    def post(self, request, pk):
        version = get_object_or_404(PolicyVersion.objects.select_related("policy"), pk=pk)
        if not selectors.is_author_or_owner(request.user, version):
            raise PermissionDenied
        form = AttachmentUploadForm(request.POST, request.FILES)
        if not form.is_valid() or "file" not in request.FILES:
            messages.error(request, "Vui lòng chọn một tệp.")
        else:
            try:
                services.add_attachment(request.user, version, request.FILES["file"], meta=_meta(request))
            except BusinessRuleViolation as exc:
                messages.error(request, exc.message)
            else:
                messages.success(request, "Đã đính kèm tệp.")
        return redirect("policies:version_detail", pk=version.pk)


class AttachmentRemoveView(PermissionRequiredMixin, View):
    required_permissions = ("policies.change_policyversion",)
    http_method_names = ["post"]

    def post(self, request, pk):
        attachment = get_object_or_404(
            PolicyAttachment.objects.select_related("version__policy", "file"), pk=pk
        )
        if not selectors.is_author_or_owner(request.user, attachment.version):
            raise PermissionDenied
        try:
            services.remove_attachment(request.user, attachment, meta=_meta(request))
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, "Đã gỡ tệp đính kèm khỏi bản nháp.")
        return redirect("policies:version_detail", pk=attachment.version_id)


class AttachmentDownloadView(PermissionRequiredMixin, View):
    """Permission-checked download; out-of-scope versions give 404 (TC-UA-18)."""

    required_permissions = ()

    def get(self, request, pk):
        attachment = (
            PolicyAttachment.objects.filter(pk=pk, version__in=selectors.visible_versions(request.user))
            .select_related("file", "version")
            .first()
        )
        if attachment is None:
            _out_of_scope(request, PolicyAttachment, pk, "attachment")
        from django.core.files.storage import default_storage

        stored = attachment.file
        try:
            handle = default_storage.open(stored.storage_path, "rb")
        except FileNotFoundError:
            handle = None
        digest = hashlib.sha256()
        if handle is not None:
            with handle:
                for chunk in iter(lambda: handle.read(64 * 1024), b""):
                    digest.update(chunk)
        if handle is None or digest.hexdigest() != stored.sha256:
            record_event(
                category=Category.INTEGRITY,
                action="INTEGRITY_MISMATCH",
                result=Result.FAILURE,
                actor=request.user,
                resource_type="attachment",
                resource_id=attachment.pk,
                policy_version_id=attachment.version_id,
                changes={"file_id": str(stored.pk)},
                failure_reason="STORED_FILE_HASH_MISMATCH",
                request_meta=_meta(request),
            )
            return HttpResponse(
                "Tệp không toàn vẹn; sự kiện đã được ghi nhận.",
                status=409,
                content_type="text/plain; charset=utf-8",
            )
        record_event(
            category=Category.POLICY,
            action="ATTACHMENT_DOWNLOADED",
            actor=request.user,
            resource_type="attachment",
            resource_id=attachment.pk,
            policy_version_id=attachment.version_id,
            changes={"name": attachment.original_name},
            request_meta=_meta(request),
        )
        response = FileResponse(
            default_storage.open(stored.storage_path, "rb"),
            as_attachment=True,
            filename=attachment.original_name,
            content_type=stored.content_type,
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response


# ---------------------------------------------------------------- categories


class CategoryListView(PermissionRequiredMixin, TemplateView):
    required_permissions = ("policies.manage_category",)
    template_name = "policies/category_list.html"

    def get_context_data(self, **kwargs):
        from django.db.models import Count

        return {
            **super().get_context_data(**kwargs),
            "categories": PolicyCategory.objects.annotate(policy_count=Count("policies")).order_by("name"),
        }


class CategoryFormView(PermissionRequiredMixin, View):
    required_permissions = ("policies.manage_category",)

    def get(self, request, pk=None):
        category = get_object_or_404(PolicyCategory, pk=pk) if pk else None
        return render(
            request,
            "policies/category_form.html",
            {"form": CategoryForm(instance=category), "category": category},
        )

    def post(self, request, pk=None):
        category = get_object_or_404(PolicyCategory, pk=pk) if pk else None
        form = CategoryForm(request.POST, instance=PolicyCategory.objects.get(pk=pk) if pk else None)
        if form.is_valid():
            try:
                if category:
                    services.update_category(request.user, category, form.cleaned_data, meta=_meta(request))
                else:
                    services.create_category(request.user, form.cleaned_data, meta=_meta(request))
            except BusinessRuleViolation as exc:
                form.add_error(None, exc.message)
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Đã lưu danh mục.")
                return redirect("policies:category_list")
        return render(request, "policies/category_form.html", {"form": form, "category": category})


class CategoryStatusView(PermissionRequiredMixin, View):
    required_permissions = ("policies.manage_category",)
    http_method_names = ["post"]

    def post(self, request, pk):
        category = get_object_or_404(PolicyCategory, pk=pk)
        try:
            services.set_category_active(
                request.user, category, request.POST.get("active") == "1", meta=_meta(request)
            )
        except BusinessRuleViolation as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, "Đã cập nhật trạng thái danh mục.")
        return redirect("policies:category_list")
