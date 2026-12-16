"""Calendar helpers shared by workflow and review scheduling."""

import calendar
from datetime import date


def add_months(day: date, months: int) -> date:
    """Add calendar months; clamp to the last day of the target month (31/01 + 3 -> 30/04)."""
    year_offset, month_index = divmod(day.month - 1 + months, 12)
    year, month = day.year + year_offset, month_index + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
