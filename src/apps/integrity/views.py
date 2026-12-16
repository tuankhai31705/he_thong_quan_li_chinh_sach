"""Integrity pages (FR-05.07/08): run checks on demand and read the results."""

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
from apps.policies.models import PolicyVersion

from . import services
from .models import IntegrityFinding, IntegrityRun


def _flash(request, run):
    if run.mismatch_count:
        messages.error(request, f"Phát hiện {run.mismatch_count} sai lệch toàn vẹn. Xem chi tiết bên dưới.")
    else:
        messages.success(request, f"Đã kiểm tra {run.versions_checked} phiên bản: không phát hiện sai lệch.")


class IntegrityOverviewView(PermissionRequiredMixin, View):
    required_permissions = ("policies.verify_integrity",)

    def get(self, request):
        runs = services.recent_runs()
        latest = IntegrityRun.objects.first()
        findings = (
            IntegrityFinding.objects.filter(run=latest).select_related("version", "version__policy")
            if latest
            else []
        )
        return render(
            request, "integrity/overview.html", {"runs": runs, "latest": latest, "findings": findings}
        )


class RunAllView(PermissionRequiredMixin, View):
    required_permissions = ("policies.verify_integrity",)

    def post(self, request):
        try:
            run = services.run_integrity_check(request.user, meta=RequestMeta.from_request(request))
        except BusinessRuleViolation as exc:
            raise PermissionDenied from exc
        _flash(request, run)
        return redirect("integrity:overview")


class VerifyVersionView(PermissionRequiredMixin, View):
    required_permissions = ("policies.verify_integrity",)

    def post(self, request, pk):
        version = policy_selectors.get_visible_version(request.user, pk)
        if version is None:
            if PolicyVersion.objects.filter(pk=pk).exists():
                record_out_of_scope(request, "policy_version", pk)
            raise Http404
        try:
            run = services.run_integrity_check(request.user, version, meta=RequestMeta.from_request(request))
        except BusinessRuleViolation as exc:
            if exc.code == ErrorCode.PERMISSION_DENIED:
                raise PermissionDenied from exc
            raise
        _flash(request, run)
        return redirect("policies:version_detail", pk=version.pk)
