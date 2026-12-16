"""Holder of the Module 08 permissions (no table: managed=False)."""

from django.db import models


class ReportAccess(models.Model):
    class Meta:
        managed = False
        default_permissions = ()
        permissions = [
            ("view_dashboard", "Xem dashboard"),
            ("view_reports", "Xem báo cáo"),
            ("export_reports", "Xuất báo cáo"),
        ]

    def __str__(self) -> str:
        return "report access"
