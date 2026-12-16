"""Results of integrity checks (FR-05.07/08). Append-only (trigger): a later run supersedes an
earlier one instead of editing it, so the history of detections is kept."""

from django.db import models
from django.db.models import Q
from django.utils import timezone


class FindingKind(models.TextChoices):
    CONTENT_HASH = "CONTENT_HASH", "Nội dung không khớp mã băm"
    FILE_HASH = "FILE_HASH", "Tệp đính kèm không khớp mã băm"
    APPROVAL_SIGNATURE = "APPROVAL_SIGNATURE", "Bản ghi phê duyệt không khớp chữ ký"


class IntegrityRun(models.Model):
    version = models.ForeignKey(
        "policies.PolicyVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )  # NULL = every version
    run_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    scheduled = models.BooleanField(default=False)
    started_at = models.DateTimeField(default=timezone.now)
    versions_checked = models.PositiveIntegerField(default=0)
    mismatch_count = models.PositiveIntegerField(default=0)

    class Meta:
        default_permissions = ()
        ordering = ["-id"]

    def __str__(self) -> str:
        return f"integrity run {self.pk}"


class IntegrityFinding(models.Model):
    run = models.ForeignKey(IntegrityRun, on_delete=models.PROTECT, related_name="findings")
    version = models.ForeignKey("policies.PolicyVersion", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=24, choices=FindingKind.choices)
    detail = models.CharField(max_length=300, blank=True)

    class Meta:
        default_permissions = ()
        ordering = ["id"]
        indexes = [models.Index(fields=["version", "run"], name="ix_finding_version_run")]
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=FindingKind.values), name="finding_kind_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.kind} on version {self.version_id}"
