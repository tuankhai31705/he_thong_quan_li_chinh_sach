"""Dashboard, JSON chart API and reports (Module 08)."""

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views import View

from apps.audit.models import Category
from apps.audit.services import record_event
from apps.core.permissions import PermissionRequiredMixin
from apps.core.request_meta import RequestMeta
from apps.policies.models import Policy

from . import exports, reports, selectors
from .forms import VersionsFilterForm

REPORT_KEYS = ("versions", "reviews", "evidence")
REPORT_TITLES = {
    "versions": "Lịch sử phiên bản",
    "reviews": "Tình trạng rà soát",
    "evidence": "Bằng chứng kiểm toán",
}
CHARTS = ("by-category", "by-department", "ack-rate", "activity")


def _bad(message):
    return JsonResponse({"error": message}, status=400)


def _int_param(request, name, low, high, default):
    raw = request.GET.get(name)
    if raw is None:
        return default
    if not raw.isdigit() or not low <= int(raw) <= high:
        return None
    return int(raw)


def _line_points(values, width=480, height=120, pad=6):
    """SVG polyline points for the activity chart (numbers only, nothing user-controlled)."""
    if not values:
        return ""
    top = max(max(values), 1)
    step = (width - 2 * pad) / max(len(values) - 1, 1)
    return " ".join(
        f"{pad + i * step:.1f},{height - pad - (v / top) * (height - 2 * pad):.1f}"
        for i, v in enumerate(values)
    )


class DashboardView(PermissionRequiredMixin, View):
    required_permissions = ("reports.view_dashboard",)

    def get(self, request):
        data = selectors.summary(request.user)
        context = {"summary": data, "scope": data["scope"]}
        if data["scope"] in (selectors.ORGANIZATION, selectors.OWNED, selectors.ASSIGNED):
            act = selectors.activity(request.user)
            context.update(
                by_category=_pairs(selectors.by_category(request.user)),
                by_department=_pairs(selectors.by_department(request.user)),
                activity=act,
                activity_points=_line_points(act["series"][0]["data"]),
                activity_total=sum(act["series"][0]["data"]),
            )
            if request.user.has_perm("distribution.view_ack_status"):
                context["ack"] = selectors.ack_rate(request.user)
        return render(request, "reports/dashboard.html", context)


def _pairs(chart):
    return [
        {"label": label, "effective": e, "other": o, "total": e + o}
        for label, e, o in zip(
            chart["labels"], chart["series"][0]["data"], chart["series"][1]["data"], strict=True
        )
    ]


class SummaryApi(PermissionRequiredMixin, View):
    required_permissions = ("reports.view_dashboard",)

    def get(self, request):
        return JsonResponse(selectors.summary(request.user))


class ChartApi(PermissionRequiredMixin, View):
    required_permissions = ("reports.view_dashboard",)

    def get(self, request, chart):
        if chart not in CHARTS:
            return _bad("Biểu đồ không hợp lệ.")
        scope = selectors.scope_of(request.user)
        if scope in (None, selectors.ACCOUNTS):
            return JsonResponse({"error": "Không có dữ liệu chính sách trong phạm vi của bạn."}, status=403)
        if chart == "by-category":
            return JsonResponse(selectors.by_category(request.user))
        if chart == "by-department":
            return JsonResponse(selectors.by_department(request.user))
        if chart == "ack-rate":
            if not request.user.has_perm("distribution.view_ack_status"):
                return JsonResponse({"error": "Không đủ quyền xem tỷ lệ xác nhận."}, status=403)
            limit = _int_param(
                request, "limit", selectors.ACK_LIMIT[0], selectors.ACK_LIMIT[1], selectors.ACK_LIMIT[2]
            )
            if limit is None:
                return _bad("limit phải từ 1 đến 50.")
            return JsonResponse(selectors.ack_rate(request.user, limit))
        days = _int_param(
            request,
            "days",
            selectors.ACTIVITY_DAYS[0],
            selectors.ACTIVITY_DAYS[1],
            selectors.ACTIVITY_DAYS[2],
        )
        if days is None:
            return _bad("days phải từ 7 đến 90.")
        return JsonResponse(selectors.activity(request.user, days))


class ReportIndexView(PermissionRequiredMixin, View):
    required_permissions = ("reports.view_reports",)

    def get(self, request):
        return render(request, "reports/index.html")


def _build(request, key):
    """Returns (report, form, error). `error` is a message for HTTP 400."""
    form = None
    if key == "versions":
        form = VersionsFilterForm(request.GET)
        if not form.is_valid():
            return None, form, "Tham số lọc không hợp lệ."
        try:
            return reports.versions_report(request.user, **form.cleaned_data), form, None
        except reports.ReportError as exc:
            return None, form, str(exc)
    if key == "reviews":
        return reports.reviews_report(request.user), None, None
    raw = request.GET.get("policy", "")
    if not raw.isdigit():
        return None, None, "Chọn chính sách cần lập báo cáo."
    policy = Policy.objects.filter(pk=int(raw)).first()
    if policy is None:
        raise Http404
    return reports.evidence_report(request.user, policy), None, None


class ReportView(PermissionRequiredMixin, View):
    required_permissions = ("reports.view_reports",)

    def get(self, request, report):
        if report not in REPORT_KEYS:
            raise Http404
        built, form, error = _build(request, report)
        context = {
            "key": report,
            "report_title": REPORT_TITLES[report],
            "form": form,
            "report": built,
            "error": error,
            "policies": Policy.objects.order_by("code") if report == "evidence" else None,
            "can_export": request.user.has_perm("reports.export_reports"),
            "query": request.GET.urlencode(),
        }
        return render(request, "reports/report.html", context, status=400 if error and request.GET else 200)


class ReportExportView(PermissionRequiredMixin, View):
    required_permissions = ("reports.export_reports",)

    def get(self, request, report, fmt):
        if report not in REPORT_KEYS or fmt not in ("csv", "pdf"):
            raise Http404
        built, _form, error = _build(request, report)
        if error:
            return HttpResponse(error, status=400, content_type="text/plain; charset=utf-8")
        body = exports.to_csv(built) if fmt == "csv" else exports.to_pdf(built, request.user.username)
        limit = exports.CSV_MAX_ROWS if fmt == "csv" else exports.PDF_MAX_ROWS
        record_event(
            category=Category.INTEGRITY,
            action="REPORT_EXPORTED",
            actor=request.user,
            resource_type="report",
            resource_id=report,
            changes={"format": fmt, "rows": min(len(built.rows), limit), "criteria": built.criteria},
            request_meta=RequestMeta.from_request(request),
        )
        stamp = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        response = HttpResponse(
            body, content_type="text/csv; charset=utf-8" if fmt == "csv" else "application/pdf"
        )
        response["Content-Disposition"] = f'attachment; filename="{report}-{stamp}.{fmt}"'
        response["Cache-Control"] = "no-store"
        return response
