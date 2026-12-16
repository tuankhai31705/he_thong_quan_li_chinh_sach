"""Append-only audit log (FR-07, BR-07.01, DATABASE_DESIGN §3.13).

Protection layers: (1) no business function edits or deletes entries,
(2) model/queryset refuse update and delete, (3) DB triggers (migration 0002),
(4) hash chain + HMAC detect changes made around layers 1-3.
"""

from django.db import models


class AuditLogImmutableError(Exception):
    """Raised on any attempt to modify or delete an audit log entry."""


class Category(models.TextChoices):
    AUTH = "AUTH", "Xác thực"
    ACCESS = "ACCESS", "Truy cập"
    ADMIN = "ADMIN", "Quản trị"
    POLICY = "POLICY", "Chính sách"
    WORKFLOW = "WORKFLOW", "Quy trình"
    DISTRIBUTION = "DISTRIBUTION", "Phổ biến"
    REVIEW = "REVIEW", "Rà soát"
    INTEGRITY = "INTEGRITY", "Toàn vẹn"
    SYSTEM = "SYSTEM", "Hệ thống"


class Result(models.TextChoices):
    SUCCESS = "SUCCESS", "Thành công"
    FAILURE = "FAILURE", "Thất bại"
    DENIED = "DENIED", "Bị từ chối"


SECURITY_CATEGORIES = (Category.AUTH, Category.ACCESS)


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AuditLogImmutableError("Audit log entries cannot be updated.")

    def delete(self):
        raise AuditLogImmutableError("Audit log entries cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise AuditLogImmutableError("Audit log entries cannot be updated.")


class AuditLog(models.Model):
    event_id = models.UUIDField(unique=True, editable=False)
    sequence = models.BigIntegerField(unique=True, editable=False)
    timestamp = models.DateTimeField(db_index=True, editable=False)
    actor_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    actor_username = models.CharField(max_length=150, null=True, blank=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    action = models.CharField(max_length=50, db_index=True)
    resource_type = models.CharField(max_length=50, null=True, blank=True)
    resource_id = models.CharField(max_length=64, null=True, blank=True)
    policy_version_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    result = models.CharField(max_length=10, choices=Result.choices)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=200, null=True, blank=True)
    request_id = models.UUIDField(null=True, blank=True)
    before_state = models.CharField(max_length=30, null=True, blank=True)
    after_state = models.CharField(max_length=30, null=True, blank=True)
    changes = models.JSONField(default=dict)
    failure_reason = models.CharField(max_length=500, null=True, blank=True)
    prev_hash = models.CharField(max_length=64)
    entry_hash = models.CharField(max_length=64, unique=True)
    hmac_key_id = models.CharField(max_length=8, default="v1")
    hmac = models.CharField(max_length=64)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        ordering = ["-sequence"]
        default_permissions = ("view",)
        permissions = [
            ("view_security_log", "Xem nhật ký xác thực và truy cập"),
            ("export_auditlog", "Xuất nhật ký kiểm toán"),
            ("verify_audit_chain", "Xác minh chuỗi nhật ký"),
        ]
        indexes = [
            models.Index(fields=["category", "timestamp"], name="audit_cat_ts_idx"),
            models.Index(fields=["resource_type", "resource_id"], name="audit_resource_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(result__in=["SUCCESS", "FAILURE", "DENIED"]), name="audit_result_valid"
            ),
            models.CheckConstraint(condition=models.Q(sequence__gte=1), name="audit_sequence_positive"),
        ]

    def __str__(self) -> str:
        return f"#{self.sequence} {self.action} {self.result}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AuditLogImmutableError("Audit log entries cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditLogImmutableError("Audit log entries cannot be deleted.")


class AuditCheckpoint(models.Model):
    """Chain head exported outside the database to detect truncation (BR-07.07)."""

    sequence = models.BigIntegerField()
    entry_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    export_path = models.CharField(max_length=500)

    class Meta:
        ordering = ["-sequence"]
        default_permissions = ("view",)

    def __str__(self) -> str:
        return f"Checkpoint #{self.sequence}"
