"""CSV/PDF for reports; shares the formula-injection guard and font logic with the audit export."""

from __future__ import annotations

import csv
from io import BytesIO, StringIO

from apps.audit.exports import _font_path, _strip_marks, safe_cell

CSV_MAX_ROWS = 50_000
PDF_MAX_ROWS = 2_000


def to_csv(report) -> bytes:
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(report.columns)
    for row in report.rows[:CSV_MAX_ROWS]:
        writer.writerow([safe_cell(c) for c in row])
    return ("﻿" + out.getvalue()).encode("utf-8")


def to_pdf(report, generated_by: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font = "Helvetica"
    path = _font_path()
    if path:
        try:
            pdfmetrics.registerFont(TTFont("ReportFont", path))
            font = "ReportFont"
        except Exception:  # noqa: BLE001 - unreadable font: fall back to no diacritics
            font = "Helvetica"
    fix = (lambda s: s) if font != "Helvetica" else _strip_marks
    styles = getSampleStyleSheet()
    for style in styles.byName.values():
        style.fontName = font

    def cell(text):
        return Paragraph(fix(str(text)).replace("&", "&amp;").replace("<", "&lt;"), styles["BodyText"])

    rows = [[cell(c) for c in report.columns]] + [[cell(c) for c in r] for r in report.rows[:PDF_MAX_ROWS]]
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
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24
    )
    note = f"Người xuất: {generated_by}. Tối đa {PDF_MAX_ROWS} dòng đầu; dùng CSV để xuất đầy đủ."
    doc.build(
        [
            Paragraph(fix(report.title), styles["Title"]),
            Paragraph(fix(note), styles["BodyText"]),
            Spacer(1, 8),
            table,
        ]
    )
    return buffer.getvalue()
