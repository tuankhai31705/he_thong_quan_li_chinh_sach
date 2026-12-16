"""Line diff and metadata comparison of two versions (FR-05.04). Pure functions; the output is
plain text rendered with Django auto-escaping (no HTML is built here)."""

from __future__ import annotations

import difflib

CONTEXT_LINES = 3
EXACT_DIFF_LINES = 2000  # above this, difflib's popularity heuristic keeps the cost near-linear
MAX_DIFF_LINES = 100_000  # beyond this the comparison is refused (CPU guard)
LABELS = {
    "title": "Tên chính sách",
    "classification": "Phân loại",
    "purpose": "Mục đích",
    "scope_text": "Phạm vi áp dụng",
    "change_type": "Loại thay đổi",
    "change_reason": "Lý do thay đổi",
}


def line_diff(old: str, new: str, context: int = CONTEXT_LINES) -> dict:
    """Rows are (kind, text) with kind in same/add/del/gap; long unchanged runs collapse to a gap."""
    a, b = old.splitlines(), new.splitlines()
    if max(len(a), len(b)) > MAX_DIFF_LINES:
        return {"rows": [], "added": 0, "removed": 0, "changes": 0, "identical": False, "too_large": True}
    # Exact matching is quadratic on repetitive text (a 500 KB document could pin a worker for hours).
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=max(len(a), len(b)) > EXACT_DIFF_LINES)
    rows: list[tuple[str, str]] = []
    added = removed = blocks = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            rows.extend(("same", line) for line in a[i1:i2])
            continue
        blocks += 1
        removed += i2 - i1
        added += j2 - j1
        rows.extend(("del", line) for line in a[i1:i2])
        rows.extend(("add", line) for line in b[j1:j2])
    return {
        "rows": _collapse(rows, context),
        "added": added,
        "removed": removed,
        "changes": blocks,
        "identical": blocks == 0,
        "too_large": False,
    }


def _collapse(rows, context):
    keep = [False] * len(rows)
    for index, (kind, _) in enumerate(rows):
        if kind != "same":
            for near in range(max(0, index - context), min(len(rows), index + context + 1)):
                keep[near] = True
    if all(keep) or not any(keep):
        return rows if any(keep) else [("gap", str(len(rows)))] if rows else []
    result, skipped = [], 0
    for flag, row in zip(keep, rows, strict=True):
        if flag:
            if skipped:
                result.append(("gap", str(skipped)))
                skipped = 0
            result.append(row)
        else:
            skipped += 1
    if skipped:
        result.append(("gap", str(skipped)))
    return result


def attachment_names(version) -> list[str]:
    return sorted(a.original_name for a in version.attachments.all())


def metadata_diff(old, new) -> list[dict]:
    items = []
    for field, label in LABELS.items():
        before = getattr(old, f"get_{field}_display", None)
        after = getattr(new, f"get_{field}_display", None)
        before = before() if before else getattr(old, field)
        after = after() if after else getattr(new, field)
        items.append({"label": label, "old": before, "new": after, "changed": before != after})
    names_old, names_new = attachment_names(old), attachment_names(new)
    items.append(
        {
            "label": "Tệp đính kèm",
            "old": ", ".join(names_old) or "—",
            "new": ", ".join(names_new) or "—",
            "changed": names_old != names_new,
        }
    )
    return items
