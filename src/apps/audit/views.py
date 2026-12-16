"""Audit log pages (Module 07): search, detail, export, chain verification. Read-only:
there is no route that creates, edits or deletes an entry (BR-07.02)."""

import json

from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views import View

from apps.core.access_log import record_out_of_scope
from apps.core.permissions import PermissionRequiredMixin
from apps.core.request_meta import RequestMeta

from . import exports
from .forms import AuditFilterForm
from .models import AuditLog, Category, Result
from .queries import apply_filters, visible_entries
from .services import record_event
from .verification import run_verification

READ_PERMISSIONS = ("audit.view_auditlog", "audit.view_security_log")


def _filtered(request):
    form = AuditFilterForm(request.GET)
    if form.is_valid():
        return form, apply_filters(visible_entries(request.user), form.cleaned_data)
    return form, AuditLog.objects.none()


def _criteria(form) -> dict:
    if not form.is_valid():
        return {}
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in form.cleaned_data.items() if v}


class LogListView(PermissionRequiredMixin, View):
    any_permissions = READ_PERMISSIONS

    def get(self, request):
        form, entries = _filtered(request)
        page = Paginator(entries, 50).get_page(request.GET.get("page"))
        filters = {k: v for k, v in request.GET.items() if k != "page" and v}
        return render(
            request,
            "audit/log_list.html",
            {
                "form": form,
                "page": page,
                "filters": filters,
                "can_export": request.user.has_perm("audit.export_auditlog"),
                "can_verify": request.user.has_perm("audit.verify_audit_chain"),
                "scope_note": not request.user.has_perm("audit.view_auditlog"),
            },
        )


class LogDetailView(PermissionRequiredMixin, View):
    any_permissions = READ_PERMISSIONS

    def get(self, request, pk):
        entry = visible_entries(request.user).filter(pk=pk).first()
        if entry is None:
            if AuditLog.objects.filter(pk=pk).exists():
                record_out_of_scope(request, "audit_log", pk)
            raise Http404
        return render(
            request,
            "audit/log_detail.html",
            {
                "entry": entry,
                "changes_json": json.dumps(entry.changes, ensure_ascii=False, indent=2, sort_keys=True),
            },
        )


class ExportView(PermissionRequiredMixin, View):
    required_permissions = ("audit.export_auditlog",)

    def get(self, request):
        fmt = request.GET.get("format", "csv")
        if fmt not in ("csv", "pdf"):
            raise Http404
        form, entries = _filtered(request)
        if not form.is_valid():
            return render(
                request,
                "audit/log_list.html",
                {"form": form, "page": Paginator(entries, 50).get_page(1), "filters": {}},
                status=400,
            )
        count = entries.count()
        limit = exports.CSV_MAX_ROWS if fmt == "csv" else exports.PDF_MAX_ROWS
        stamp = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        if fmt == "csv":
            body, content_type = exports.to_csv(entries), "text/csv; charset=utf-8"
        else:
            body, _ = exports.to_pdf(
                entries,
                "Nhật ký kiểm toán",
                request.user.username,
                json.dumps(_criteria(form), ensure_ascii=False),
            )
            content_type = "application/pdf"
        record_event(
            category=Category.INTEGRITY,
            action="AUDIT_EXPORTED",
            actor=request.user,
            resource_type="audit_log",
            changes={"format": fmt, "rows": min(count, limit), "matched": count, "criteria": _criteria(form)},
            request_meta=RequestMeta.from_request(request),
        )
        response = HttpResponse(body, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="audit-{stamp}.{fmt}"'
        response["Cache-Control"] = "no-store"
        return response


class VerifyView(PermissionRequiredMixin, View):
    required_permissions = ("audit.verify_audit_chain",)

    def get(self, request):
        last = (
            AuditLog.objects.filter(category=Category.INTEGRITY, action="AUDIT_CHAIN_VERIFIED")
            .order_by("-sequence")
            .first()
        )
        return render(request, "audit/verify.html", {"last": last, "result": None})

    def post(self, request):
        result = run_verification(request.user, RequestMeta.from_request(request))
        last = AuditLog.objects.filter(action="AUDIT_CHAIN_VERIFIED").order_by("-sequence").first()
        return render(
            request,
            "audit/verify.html",
            {"last": last, "result": result, "Result": Result},
            status=200 if result.ok else 200,
        )
