"""Safe CSV/PDF export of audit entries (FR-07.08, TH-20)."""

from __future__ import annotations

import csv
import json
import unicodedata
from io import BytesIO, StringIO
from pathlib import Path

from django.conf import settings

CSV_MAX_ROWS = 50_000
PDF_MAX_ROWS = 2_000
COLUMNS = [
    ("sequence", "STT"),
    ("timestamp", "Thời điểm"),
    ("actor_username", "Người thực hiện"),
    ("category", "Nhóm"),
    ("action", "Hành động"),
    ("resource_type", "Loại TN"),
    ("resource_id", "Mã TN"),
    ("policy_version_id", "Phiên bản"),
    ("result", "Kết quả"),
    ("ip_address", "IP"),
    ("failure_reason", "Lý do lỗi"),
    ("entry_hash", "Mã băm"),
]
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    """Neutralise spreadsheet formula injection: a cell that starts with = + - @ is prefixed with '."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_START) else text


def _row(entry) -> list[str]:
    values = []
    for name, _ in COLUMNS:
        value = getattr(entry, name)
        if name == "timestamp":
            value = value.isoformat()
        values.append(safe_cell(value))
    return values


def to_csv(entries) -> bytes:
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow([label for _, label in COLUMNS] + ["Thay đổi (JSON)"])
    for entry in entries[:CSV_MAX_ROWS]:
        writer.writerow(
            _row(entry) + [safe_cell(json.dumps(entry.changes, ensure_ascii=False, sort_keys=True))]
        )
    return ("\ufeff" + out.getvalue()).encode("utf-8")  # BOM so Excel reads UTF-8


def _font_path() -> str | None:
    candidates = [
        getattr(settings, "AUDIT_PDF_FONT", ""),
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def _strip_marks(text: str) -> str:
    text = text.replace("Đ", "D").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def to_pdf(entries, title: str, generated_by: str, criteria: str) -> tuple[bytes, bool]:
    """Returns (pdf bytes, diacritics_kept). Without a Unicode font the text is written without
    Vietnamese diacritics (Helvetica) instead of failing."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    path = _font_path()
    font = "Helvetica"
    if path:
        try:
            pdfmetrics.registerFont(TTFont("AuditFont", path))
            font = "AuditFont"
        except Exception:  # noqa: BLE001 - unreadable font file: fall back
            path = None
    keep = font != "Helvetica"
    fix = (lambda s: s) if keep else _strip_marks

    columns = [
        c
        for c in COLUMNS
        if c[0]
        in (
            "sequence",
            "timestamp",
            "actor_username",
            "category",
            "action",
            "resource_type",
            "resource_id",
            "result",
            "entry_hash",
        )
    ]
    styles = getSampleStyleSheet()
    for style in styles.byName.values():
        style.fontName = font
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24
    )
    rows = [[fix(label) for _, label in columns]]
    for entry in entries[:PDF_MAX_ROWS]:
        cells = []
        for name, _ in columns:
            value = getattr(entry, name)
            text = (
                value.strftime("%d/%m/%Y %H:%M:%S")
                if name == "timestamp"
                else ("" if value is None else str(value))
            )
            if name == "entry_hash":
                text = text[:16] + "…" if keep else text[:16] + "..."
            cells.append(Paragraph(fix(text).replace("&", "&amp;").replace("<", "&lt;"), styles["BodyText"]))
        rows.append(cells)
    table = Table(rows, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    note = f"Tối đa {PDF_MAX_ROWS} dòng đầu; dùng CSV để xuất đầy đủ."
    story = [
        Paragraph(fix(title), styles["Title"]),
        Paragraph(
            fix(f"Người xuất: {generated_by}. Tiêu chí: {criteria or 'không lọc'}. {note}"),
            styles["BodyText"],
        ),
        Spacer(1, 8),
        table,
    ]
    doc.build(story)
    return buffer.getvalue(), keep
