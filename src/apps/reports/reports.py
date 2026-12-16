"""Report builders (FR-08.05..07). Each returns a Report: a title, column headers and rows of plain
strings, so the same data feeds the HTML table, the CSV and the PDF."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from django.conf import settings
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.distribution.models import Acknowledgement, PolicyRecipient, RecipientStatus
from apps.policies import selectors as policy_selectors
from apps.policies.models import Policy, PolicyStatus, PolicyVersion
from apps.reviews.models import PolicyReviewResult, PolicyReviewTask, TaskStatus
from apps.workflow import engine
from apps.workflow.models import ApprovalDecision, WorkflowTransition

MAX_RANGE_DAYS = 366
MASKED = "(không có quyền xem)"


class ReportError(ValueError):
    """Invalid report parameters (reported as HTTP 400)."""


@dataclass
class Report:
    key: str
    title: str
    columns: list[str]
    rows: list[list[str]]
    criteria: dict = field(default_factory=dict)


def _fmt(value) -> str:
    if value is None or value == "":
        return ""
    if hasattr(value, "tzinfo") and value.tzinfo is not None:
        return timezone.localtime(value).strftime("%d/%m/%Y %H:%M")
    if hasattr(value, "strftime"):
        return value.strftime("%d/%m/%Y")
    return str(value)


def _name(user) -> str:
    return "" if user is None else (user.full_name or user.username)


def check_range(date_from, date_to) -> None:
    if date_from and date_to:
        if date_from > date_to:
            raise ReportError("Khoảng thời gian không hợp lệ.")
        if (date_to - date_from).days > MAX_RANGE_DAYS:
            raise ReportError(f"Khoảng thời gian tối đa {MAX_RANGE_DAYS} ngày.")


def _title(user, version_or_policy_visible: bool, title: str) -> str:
    return title if version_or_policy_visible else MASKED


def versions_report(user, *, code="", status="", date_from=None, date_to=None) -> Report:
    check_range(date_from, date_to)
    qs = PolicyVersion.objects.select_related("policy", "created_by", "approved_by").order_by(
        "policy__code", "major", "minor", "revision"
    )
    if code:
        qs = qs.filter(policy__code__icontains=code)
    if status:
        qs = qs.filter(status=status)
    tz = timezone.get_current_timezone()
    if date_from:
        qs = qs.filter(created_at__gte=timezone.make_aware(datetime.combine(date_from, time.min), tz))
    if date_to:
        end = date_to + timedelta(days=1)
        qs = qs.filter(created_at__lt=timezone.make_aware(datetime.combine(end, time.min), tz))
    visible = set(policy_selectors.visible_versions(user).values_list("pk", flat=True))
    rows = [
        [
            v.policy.code,
            _title(user, v.pk in visible, v.title),
            v.label,
            v.get_status_display(),
            v.get_change_type_display(),
            _fmt(v.created_at),
            _name(v.created_by),
            _fmt(v.approved_at),
            _name(v.approved_by),
            _fmt(v.effective_date),
            _fmt(v.superseded_at or v.withdrawn_at or v.archived_at),
            v.content_hash,
        ]
        for v in qs
    ]
    return Report(
        "versions",
        "Lịch sử phiên bản",
        [
            "Mã",
            "Tên",
            "Phiên bản",
            "Trạng thái",
            "Loại thay đổi",
            "Tạo lúc",
            "Người tạo",
            "Phê duyệt lúc",
            "Người phê duyệt",
            "Hiệu lực từ",
            "Kết thúc",
            "Mã băm nội dung",
        ],
        rows,
        {"code": code, "status": status, "date_from": _fmt(date_from), "date_to": _fmt(date_to)},
    )


def reviews_report(user, today=None) -> Report:
    today = today or timezone.localdate()
    soon = today + timedelta(days=settings.REVIEW_WARNING_DAYS)
    visible = set(policy_selectors.visible_policies(user).values_list("pk", flat=True))
    rows = []
    policies = (
        Policy.objects.filter(status=PolicyStatus.ACTIVE)
        .select_related("owner", "current_version")
        .order_by("next_review_date", "code")
    )
    for p in policies:
        if p.next_review_date is None:
            state = "Chưa có lịch"
        elif p.next_review_date < today:
            state = "Quá hạn"
        elif p.next_review_date <= soon:
            state = "Sắp đến hạn"
        else:
            state = "Trong hạn"
        task = (
            PolicyReviewTask.objects.filter(policy=p, status=TaskStatus.OPEN)
            .select_related("assigned_to")
            .first()
        )
        last = PolicyReviewResult.objects.filter(task__policy=p).order_by("-reviewed_at").first()
        rows.append(
            [
                p.code,
                _title(user, p.pk in visible, p.current_version.title if p.current_version else ""),
                _name(p.owner),
                f"{p.review_cycle_months} tháng",
                _fmt(p.last_reviewed_at),
                _fmt(p.next_review_date),
                state,
                f"{_name(task.assigned_to)} (hạn {_fmt(task.due_date)})" if task else "",
                last.get_outcome_display() if last else "",
            ]
        )
    return Report(
        "reviews",
        "Tình trạng rà soát định kỳ",
        [
            "Mã",
            "Tên",
            "Phụ trách",
            "Chu kỳ",
            "Rà soát gần nhất",
            "Hạn rà soát",
            "Tình trạng",
            "Nhiệm vụ đang mở",
            "Kết quả gần nhất",
        ],
        rows,
        {"as_of": _fmt(today)},
    )


def evidence_report(user, policy: Policy) -> Report:
    """Chain of evidence of one policy: drafting → review → approval → publication → acknowledgement
    → periodic review → withdrawal, with the hash/signature check and the matching audit entry."""
    versions = list(policy.versions.select_related("created_by").order_by("major", "minor", "revision"))
    ids = [v.pk for v in versions]
    events: list[tuple] = []  # (timestamp, kind, version label, actor, detail, evidence)
    label = {v.pk: v.label for v in versions}
    for v in versions:
        events.append(
            (
                v.created_at,
                "Tạo phiên bản",
                v.label,
                _name(v.created_by),
                f"{v.get_change_type_display()} – {v.change_reason}".strip(" –"),
                v.content_hash,
            )
        )
    for t in WorkflowTransition.objects.filter(version_id__in=ids).select_related("actor"):
        events.append(
            (
                t.occurred_at,
                f"Quy trình: {t.action}",
                label[t.version_id],
                _name(t.actor),
                f"{t.from_status or '—'} → {t.to_status}" + (f"; {t.comment}" if t.comment else ""),
                "",
            )
        )
    for d in ApprovalDecision.objects.filter(approval_request__version_id__in=ids).select_related(
        "decided_by", "approval_request"
    ):
        ok = engine.verify_decision_signature(d)
        events.append(
            (
                d.decided_at,
                f"Quyết định phê duyệt: {d.get_decision_display()}",
                label[d.approval_request.version_id],
                _name(d.decided_by),
                "Chữ ký hợp lệ" if ok else "CHỮ KÝ KHÔNG HỢP LỆ",
                d.content_hash,
            )
        )
    for v in versions:
        total = PolicyRecipient.objects.filter(version=v).exclude(status=RecipientStatus.CANCELLED).count()
        done = Acknowledgement.objects.filter(version=v).count()
        pub = getattr(v, "publication", None) if hasattr(v, "publication") else None
        if pub is not None:
            events.append(
                (
                    pub.published_at,
                    "Ban hành",
                    v.label,
                    _name(pub.published_by),
                    f"Hiệu lực {_fmt(pub.effective_date)}; đã xác nhận {done}/{total}",
                    "",
                )
            )
    for r in PolicyReviewResult.objects.filter(task__policy=policy).select_related("reviewed_by", "task"):
        events.append(
            (
                r.reviewed_at,
                f"Rà soát định kỳ: {r.get_outcome_display()}",
                label.get(r.task.version_id, ""),
                _name(r.reviewed_by),
                r.comments[:300],
                "",
            )
        )
    for w in policy.withdrawals.select_related("withdrawn_by"):
        events.append(
            (
                w.withdrawn_at,
                "Thu hồi",
                label.get(w.version_id, ""),
                _name(w.withdrawn_by),
                f"QĐ {w.decision_number} ngày {_fmt(w.decision_date)}: {w.reason[:300]}",
                "",
            )
        )
    audit = AuditLog.objects.filter(policy_version_id__in=ids).order_by("sequence")
    for e in audit:
        events.append(
            (
                e.timestamp,
                f"Nhật ký #{e.sequence}: {e.action} ({e.get_result_display()})",
                label.get(e.policy_version_id, ""),
                e.actor_username or "hệ thống",
                "",
                e.entry_hash,
            )
        )
    events.sort(key=lambda e: e[0])
    rows = [
        [_fmt(ts), kind, ver, actor, detail, evidence] for ts, kind, ver, actor, detail, evidence in events
    ]
    return Report(
        "evidence",
        f"Bằng chứng kiểm toán – {policy.code}",
        ["Thời điểm", "Sự kiện", "Phiên bản", "Người thực hiện", "Chi tiết", "Mã băm / chữ ký"],
        rows,
        {"policy": policy.code},
    )
