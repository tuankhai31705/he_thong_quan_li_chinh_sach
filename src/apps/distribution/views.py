"""Thin views for publication, distribution management and acknowledgement (Module 04)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views import View

from apps.core.access_log import record_out_of_scope
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import PermissionRequiredMixin
from apps.core.request_meta import RequestMeta
from apps.policies import selectors as policy_selectors
from apps.policies.models import PolicyVersion, VersionStatus
from apps.workflow import engine

from . import services
from .forms import AckForm, PublishForm, TargetsForm
from .models import PolicyPublication, PolicyRecipient, RecipientStatus


def _meta(request):
    return RequestMeta.from_request(request)


def _out_of_scope(request, model, pk, resource_type):
    if model.objects.filter(pk=pk).exists():
        record_out_of_scope(request, resource_type, pk)
    raise Http404


def _raise_if_denied(exc):
    if exc.code == ErrorCode.PERMISSION_DENIED:
        raise PermissionDenied from exc


# ------------------------------------------------------------------ publication (S11)


class PublishQueueView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.publish_version",)

    def get(self, request):
        versions = (
            policy_selectors.visible_versions(request.user)
            .filter(status__in=[VersionStatus.APPROVED, VersionStatus.PUBLISHED])
            .select_related("policy", "publication")
            .order_by("status", "-approved_at")
        )
        return render(request, "distribution/publish_queue.html", {"versions": versions})


class PublishView(PermissionRequiredMixin, View):
    required_permissions = ("workflow.publish_version",)

    def _version(self, request, pk):
        version = policy_selectors.get_visible_version(request.user, pk)
        if version is None:
            _out_of_scope(request, PolicyVersion, pk, "policy_version")
        return version

    def get(self, request, pk):
        version = self._version(request, pk)
        initial = {
            "effective_date": timezone.localdate(),
            "distribute_all": version.policy.applies_to_all,
            "departments": []
            if version.policy.applies_to_all
            else list(version.policy.scope_departments.all()),
        }
        return render(
            request,
            "distribution/publish.html",
            {"version": version, "policy": version.policy, "form": PublishForm(initial=initial)},
        )

    def post(self, request, pk):
        version = self._version(request, pk)
        form = PublishForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            try:
                engine.perform_transition(
                    version_id=version.pk,
                    action="publish",
                    actor=request.user,
                    meta=_meta(request),
                    effective_date=data["effective_date"],
                    ack_due_date=data["ack_due_date"],
                    note=data["note"],
                    targets=form.specs(),
                )
            except BusinessRuleViolation as exc:
                _raise_if_denied(exc)
                messages.error(request, exc.message)
            else:
                messages.success(request, "Đã ban hành chính sách.")
                return redirect("distribution:publication_detail", pk=version.publication.pk)
        return render(
            request, "distribution/publish.html", {"version": version, "policy": version.policy, "form": form}
        )


# ------------------------------------------------------------------ distribution status (S12)


def _can_see_publication(user, publication) -> bool:
    return (
        policy_selectors.can_view_all(user)
        or user.pk == publication.version.policy.owner_id
        or user.has_perm("policies.manage_any_policy")
    )


def _can_manage(user, publication) -> bool:
    return user.has_perm("distribution.manage_distribution") and (
        user.pk == publication.version.policy.owner_id or user.has_perm("policies.manage_any_policy")
    )


def _get_publication(request, pk):
    publication = (
        PolicyPublication.objects.select_related("version__policy", "published_by").filter(pk=pk).first()
    )
    if publication is None or not _can_see_publication(request.user, publication):
        _out_of_scope(request, PolicyPublication, pk, "publication")
    return publication


class PublicationDetailView(PermissionRequiredMixin, View):
    required_permissions = ("distribution.view_ack_status",)

    def get(self, request, pk):
        publication = _get_publication(request, pk)
        version = publication.version
        recipients = PolicyRecipient.objects.filter(version=version).select_related(
            "user", "user__department"
        )
        status = request.GET.get("status", "")
        if status in RecipientStatus.values:
            recipients = recipients.filter(status=status)
        dept = request.GET.get("department", "")
        if dept.isdigit():
            recipients = recipients.filter(user__department_id=int(dept))
        page = Paginator(recipients.order_by("user__username"), 50).get_page(request.GET.get("page"))
        return render(
            request,
            "distribution/publication_detail.html",
            {
                "publication": publication,
                "version": version,
                "policy": version.policy,
                "summary": services.ack_summary(version),
                "by_department": services.ack_by_department(version),
                "page": page,
                "targets": publication.targets.select_related("department", "group", "user", "added_by"),
                "can_manage": _can_manage(request.user, publication),
                "target_form": TargetsForm(),
                "filters": {"status": status, "department": dept},
                "statuses": RecipientStatus.choices,
            },
        )


class PublicationActionView(PermissionRequiredMixin, View):
    required_permissions = ("distribution.manage_distribution",)
    http_method_names = ["post"]

    def post(self, request, pk, action):
        if action not in ("add-targets", "remind"):
            raise Http404
        publication = _get_publication(request, pk)
        if not _can_manage(request.user, publication):
            raise PermissionDenied
        try:
            if action == "add-targets":
                form = TargetsForm(request.POST)
                if not form.is_valid() or not form.specs():
                    raise BusinessRuleViolation(ErrorCode.VALIDATION_ERROR, "Chọn ít nhất một đối tượng.")
                count = services.manage_add_targets(
                    request.user, publication, form.specs(), meta=_meta(request)
                )
                messages.success(request, f"Đã thêm {count} người nhận mới.")
            else:
                count = services.send_reminders(request.user, publication, meta=_meta(request))
                messages.success(request, f"Đã gửi nhắc nhở tới {count} người chưa xác nhận.")
        except BusinessRuleViolation as exc:
            _raise_if_denied(exc)
            messages.error(request, exc.message)
        return redirect("distribution:publication_detail", pk=publication.pk)


# ------------------------------------------------------------------ employee screens (S13, S14)


class MyPoliciesView(PermissionRequiredMixin, View):
    required_permissions = ("distribution.acknowledge_policy",)

    def get(self, request):
        rows = (
            PolicyRecipient.objects.filter(user=request.user)
            .exclude(status=RecipientStatus.CANCELLED)
            .select_related("version__policy", "version__publication")
            .order_by("status", "version__policy__code")
        )
        todo = [
            r
            for r in rows
            if r.status == RecipientStatus.PENDING and r.version.status == VersionStatus.EFFECTIVE
        ]
        upcoming = [r for r in rows if r.version.status == VersionStatus.PUBLISHED]
        done = [r for r in rows if r.status == RecipientStatus.ACKNOWLEDGED]
        return render(
            request, "distribution/my_policies.html", {"todo": todo, "upcoming": upcoming, "done": done}
        )


class MyPolicyDetailView(PermissionRequiredMixin, View):
    required_permissions = ("distribution.acknowledge_policy",)

    def get(self, request, pk):
        recipient = (
            PolicyRecipient.objects.filter(pk=pk, user=request.user)
            .select_related("version__policy", "version__publication")
            .first()
        )
        if recipient is None:
            _out_of_scope(request, PolicyRecipient, pk, "policy_recipient")
        version = recipient.version
        return render(
            request,
            "distribution/my_policy_detail.html",
            {
                "recipient": recipient,
                "version": version,
                "policy": version.policy,
                "attachments": version.attachments.select_related("file"),
                "form": AckForm(),
                "can_ack": recipient.status == RecipientStatus.PENDING
                and version.status == VersionStatus.EFFECTIVE,
            },
        )


class AcknowledgeView(PermissionRequiredMixin, View):
    required_permissions = ("distribution.acknowledge_policy",)
    http_method_names = ["post"]

    def post(self, request, pk):
        # `user` is never read from the request: the recipient row must belong to request.user.
        if not PolicyRecipient.objects.filter(pk=pk, user=request.user).exists():
            _out_of_scope(request, PolicyRecipient, pk, "policy_recipient")
        form = AckForm(request.POST)
        try:
            services.acknowledge(request.user, pk, confirmed=form.is_valid(), meta=_meta(request))
        except BusinessRuleViolation as exc:
            if exc.code == ErrorCode.ALREADY_PROCESSED:
                messages.info(request, exc.message)
            else:
                messages.error(request, exc.message)
        else:
            messages.success(request, "Đã ghi nhận xác nhận tiếp nhận của bạn.")
        return redirect("distribution:my_policy_detail", pk=pk)


class MyAcknowledgementsView(PermissionRequiredMixin, View):
    required_permissions = ("distribution.acknowledge_policy",)

    def get(self, request):
        from .models import Acknowledgement

        acks = Acknowledgement.objects.filter(user=request.user).select_related("version__policy")
        page = Paginator(acks, 25).get_page(request.GET.get("page"))
        return render(request, "distribution/my_acknowledgements.html", {"page": page})
