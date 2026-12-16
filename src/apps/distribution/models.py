"""Publication, distribution targets, recipients and acknowledgements (DATABASE_DESIGN §3.9)."""

from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class TargetType(models.TextChoices):
    ALL = "ALL", "Toàn tổ chức"
    DEPARTMENT = "DEPARTMENT", "Phòng ban"
    ROLE = "ROLE", "Vai trò"
    USER = "USER", "Cá nhân"


class RecipientStatus(models.TextChoices):
    PENDING = "PENDING", "Chưa xác nhận"
    ACKNOWLEDGED = "ACKNOWLEDGED", "Đã xác nhận"
    CANCELLED = "CANCELLED", "Đã hủy"


class PolicyPublication(models.Model):
    version = models.OneToOneField(
        "policies.PolicyVersion", on_delete=models.PROTECT, related_name="publication"
    )
    published_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    published_at = models.DateTimeField(default=timezone.now)
    effective_date = models.DateField()
    ack_due_date = models.DateField(null=True, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        default_permissions = ()
        permissions = [
            ("manage_distribution", "Thêm người nhận và gửi nhắc nhở"),
            ("view_ack_status", "Xem danh sách đã/chưa xác nhận"),
            ("acknowledge_policy", "Xác nhận tiếp nhận chính sách của chính mình"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(ack_due_date__isnull=True) | Q(ack_due_date__gte=F("effective_date")),
                name="publication_ack_due_after_effective",
            ),
        ]

    def __str__(self) -> str:
        return f"publication of version {self.version_id}"


class DistributionTarget(models.Model):
    publication = models.ForeignKey(PolicyPublication, on_delete=models.PROTECT, related_name="targets")
    target_type = models.CharField(max_length=12, choices=TargetType.choices)
    department = models.ForeignKey(
        "accounts.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    group = models.ForeignKey("auth.Group", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    added_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        default_permissions = ()
        ordering = ["added_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(target_type="ALL", department__isnull=True, group__isnull=True, user__isnull=True)
                    | Q(
                        target_type="DEPARTMENT",
                        department__isnull=False,
                        group__isnull=True,
                        user__isnull=True,
                    )
                    | Q(target_type="ROLE", group__isnull=False, department__isnull=True, user__isnull=True)
                    | Q(target_type="USER", user__isnull=False, department__isnull=True, group__isnull=True)
                ),
                name="target_matches_type",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.target_type} target of publication {self.publication_id}"

    def describe(self) -> str:
        if self.target_type == TargetType.DEPARTMENT:
            return f"Phòng ban: {self.department.name}"
        if self.target_type == TargetType.ROLE:
            return f"Vai trò: {self.group.name}"
        if self.target_type == TargetType.USER:
            return f"Cá nhân: {self.user.full_name or self.user.username}"
        return "Toàn tổ chức"


class PolicyRecipient(models.Model):
    version = models.ForeignKey("policies.PolicyVersion", on_delete=models.PROTECT, related_name="recipients")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="policy_recipients")
    first_target = models.ForeignKey(DistributionTarget, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=14, choices=RecipientStatus.choices, default=RecipientStatus.PENDING)
    assigned_at = models.DateTimeField(default=timezone.now)
    last_reminded_at = models.DateTimeField(null=True, blank=True)
    reminder_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        default_permissions = ()
        indexes = [
            models.Index(fields=["user", "status"], name="ix_recipient_user_status"),
            models.Index(fields=["version", "status"], name="ix_recipient_version_status"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["version", "user"], name="uq_recipient_version_user"),
            models.CheckConstraint(
                condition=Q(status__in=RecipientStatus.values), name="recipient_status_valid"
            ),
        ]

    def __str__(self) -> str:
        return f"recipient {self.user_id} of version {self.version_id} ({self.status})"


class Acknowledgement(models.Model):
    """Append-only (trigger). `user` always comes from the session, never from the request."""

    recipient = models.OneToOneField(
        PolicyRecipient, on_delete=models.PROTECT, related_name="acknowledgement"
    )
    version = models.ForeignKey(
        "policies.PolicyVersion", on_delete=models.PROTECT, related_name="acknowledgements"
    )
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="acknowledgements")
    acknowledged_at = models.DateTimeField(default=timezone.now)
    content_hash = models.CharField(max_length=64)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        default_permissions = ()
        ordering = ["-acknowledged_at", "-id"]
        indexes = [models.Index(fields=["user", "-acknowledged_at"], name="ix_ack_user_time")]
        constraints = [
            models.UniqueConstraint(fields=["version", "user"], name="uq_ack_version_user"),
            models.CheckConstraint(condition=Q(content_hash__regex=r"^[0-9a-f]{64}$"), name="ack_hash_hex"),
        ]

    def __str__(self) -> str:
        return f"acknowledgement of version {self.version_id} by {self.user_id}"
