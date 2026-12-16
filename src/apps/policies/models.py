"""Policy, version, file models (DATABASE_DESIGN §3.4-3.7).

`status` of Policy/PolicyVersion is changed only by the Workflow Engine (Phase 5);
no form or view exposes it. Content of a version is frozen from PENDING_REVIEW on
(DB trigger in migration 0003, service checks in services.py).
"""

import uuid

from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q

from apps.accounts.models import Department

policy_code_validator = RegexValidator(r"^POL-[0-9]{3,6}$", "Mã chính sách có dạng POL-123 (3–6 chữ số).")
category_code_validator = RegexValidator(r"^[A-Z0-9_]{2,20}$", "Mã gồm 2–20 ký tự A–Z, 0–9 hoặc _.")
HEX64 = r"^[0-9a-f]{64}$"


class PolicyStatus(models.TextChoices):
    DRAFT = "DRAFT", "Bản nháp"
    ACTIVE = "ACTIVE", "Đang hiệu lực"
    WITHDRAWN = "WITHDRAWN", "Đã thu hồi"
    ARCHIVED = "ARCHIVED", "Đã lưu trữ"


class VersionStatus(models.TextChoices):
    DRAFT = "DRAFT", "Bản nháp"
    PENDING_REVIEW = "PENDING_REVIEW", "Chờ thẩm định"
    REVISION_REQUIRED = "REVISION_REQUIRED", "Cần chỉnh sửa"
    REVIEWED = "REVIEWED", "Đã thẩm định"
    PENDING_APPROVAL = "PENDING_APPROVAL", "Chờ phê duyệt"
    REJECTED = "REJECTED", "Bị từ chối"
    APPROVED = "APPROVED", "Đã phê duyệt"
    PUBLISHED = "PUBLISHED", "Đã ban hành"
    EFFECTIVE = "EFFECTIVE", "Đang hiệu lực"
    SUPERSEDED = "SUPERSEDED", "Đã được thay thế"
    WITHDRAWN = "WITHDRAWN", "Đã thu hồi"
    ARCHIVED = "ARCHIVED", "Đã lưu trữ"
    DISCARDED = "DISCARDED", "Đã hủy bỏ"


EDITABLE_STATUSES = (VersionStatus.DRAFT, VersionStatus.REVISION_REQUIRED)
IN_PROGRESS_STATUSES = (
    VersionStatus.DRAFT,
    VersionStatus.PENDING_REVIEW,
    VersionStatus.REVISION_REQUIRED,
    VersionStatus.REVIEWED,
    VersionStatus.PENDING_APPROVAL,
    VersionStatus.REJECTED,
    VersionStatus.APPROVED,
    VersionStatus.PUBLISHED,
)


class Classification(models.TextChoices):
    PUBLIC = "PUBLIC", "Công khai"
    INTERNAL = "INTERNAL", "Nội bộ"
    CONFIDENTIAL = "CONFIDENTIAL", "Mật"


class ChangeType(models.TextChoices):
    INITIAL = "INITIAL", "Ban đầu"
    MINOR = "MINOR", "Điều chỉnh nhỏ"
    MAJOR = "MAJOR", "Thay đổi lớn"


class PolicyCategory(models.Model):
    code = models.CharField("mã", max_length=20, unique=True, validators=[category_code_validator])
    name = models.CharField("tên danh mục", max_length=150, unique=True)
    description = models.TextField("mô tả", blank=True)
    is_active = models.BooleanField("đang sử dụng", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "danh mục chính sách"
        verbose_name_plural = "danh mục chính sách"
        default_permissions = ()
        permissions = [("manage_category", "Quản lý danh mục chính sách")]

    def __str__(self) -> str:
        return self.name


class Policy(models.Model):
    code = models.CharField("mã", max_length=20, unique=True, validators=[policy_code_validator])
    category = models.ForeignKey(PolicyCategory, on_delete=models.PROTECT, related_name="policies")
    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="owned_policies",
        verbose_name="người phụ trách",
    )
    owner_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="owned_policies",
        verbose_name="phòng ban phụ trách",
    )
    applies_to_all = models.BooleanField("áp dụng toàn tổ chức", default=False)
    scope_departments = models.ManyToManyField(
        Department, blank=True, related_name="policies_in_scope", verbose_name="phòng ban áp dụng"
    )
    review_cycle_months = models.PositiveSmallIntegerField("chu kỳ rà soát (tháng)", default=12)
    next_review_date = models.DateField(null=True, blank=True, db_index=True)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=PolicyStatus.choices, default=PolicyStatus.DRAFT, db_index=True, editable=False
    )
    current_version = models.OneToOneField(
        "PolicyVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="+", editable=False
    )
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "chính sách"
        verbose_name_plural = "chính sách"
        default_permissions = ("add",)
        permissions = [
            ("view_all_policies", "Xem mọi chính sách ở mọi trạng thái (chỉ đọc)"),
            ("change_policy_metadata", "Sửa thông tin chung của chính sách do mình phụ trách"),
            ("manage_any_policy", "Sửa thông tin chung của mọi chính sách"),
            ("verify_integrity", "Chạy kiểm tra toàn vẹn"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(review_cycle_months__in=[3, 6, 12, 24]), name="policy_review_cycle_valid"
            ),
            models.CheckConstraint(condition=Q(status__in=PolicyStatus.values), name="policy_status_valid"),
            models.CheckConstraint(
                condition=(Q(status="ACTIVE") & Q(current_version__isnull=False))
                | (~Q(status="ACTIVE") & Q(current_version__isnull=True)),
                name="policy_active_iff_current_version",
            ),
        ]

    def __str__(self) -> str:
        return self.code

    def save(self, *args, **kwargs):
        if self.pk is not None:
            stored = type(self).objects.filter(pk=self.pk).values_list("code", flat=True).first()
            if stored is not None and stored != self.code:
                raise ValueError("Policy.code is immutable (BR-02.04)")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise NotImplementedError("Policies are never deleted (BR-02.01)")

    @property
    def display_version(self):
        """Effective version if there is one, otherwise the newest one (uses prefetch when present)."""
        versions = sorted(self.versions.all(), key=lambda v: (v.major, v.minor, v.revision))
        if self.current_version_id:
            for v in versions:
                if v.pk == self.current_version_id:
                    return v
        return versions[-1] if versions else None


class PolicyVersion(models.Model):
    policy = models.ForeignKey(Policy, on_delete=models.PROTECT, related_name="versions")
    major = models.PositiveSmallIntegerField(default=1)
    minor = models.PositiveSmallIntegerField(default=0)
    revision = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(
        max_length=20, choices=VersionStatus.choices, default=VersionStatus.DRAFT, editable=False
    )
    title = models.CharField("tên chính sách", max_length=255)
    purpose = models.TextField("mục đích")
    scope_text = models.TextField("phạm vi áp dụng (mô tả)")
    content = models.TextField("nội dung (Markdown)")
    classification = models.CharField(
        "mức phân loại", max_length=20, choices=Classification.choices, default=Classification.INTERNAL
    )
    change_type = models.CharField(max_length=10, choices=ChangeType.choices, default=ChangeType.INITIAL)
    change_reason = models.TextField("lý do thay đổi", blank=True)
    based_on = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    # FK + partial unique constraint (not OneToOne): on SQLite a unique column forces a table
    # rebuild, which would drop this table's protective triggers.
    review_result = models.ForeignKey(
        "reviews.PolicyReviewResult",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="new_versions",
    )
    content_hash = models.CharField(max_length=64, editable=False)
    reviewed_hash = models.CharField(max_length=64, null=True, blank=True, editable=False)
    approved_hash = models.CharField(max_length=64, null=True, blank=True, editable=False)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    published_at = models.DateTimeField(null=True, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    effective_at = models.DateTimeField(null=True, blank=True)
    superseded_at = models.DateTimeField(null=True, blank=True)
    superseded_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    discarded_at = models.DateTimeField(null=True, blank=True)
    discarded_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    discard_reason = models.TextField(blank=True)
    lock_version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["policy_id", "-major", "-minor", "-revision"]
        verbose_name = "phiên bản chính sách"
        verbose_name_plural = "phiên bản chính sách"
        default_permissions = ("add", "change")
        constraints = [
            models.UniqueConstraint(fields=["policy", "major", "minor"], name="uq_policy_major_minor"),
            models.UniqueConstraint(
                fields=["review_result"],
                condition=Q(review_result__isnull=False),
                name="uq_one_version_per_review_result",
            ),
            models.UniqueConstraint(
                fields=["policy"], condition=Q(status="EFFECTIVE"), name="uq_one_effective_per_policy"
            ),
            models.UniqueConstraint(
                fields=["policy"],
                condition=Q(status__in=[s.value for s in IN_PROGRESS_STATUSES]),
                name="uq_one_in_progress_per_policy",
            ),
            models.CheckConstraint(condition=Q(major__gte=1), name="version_major_positive"),
            models.CheckConstraint(condition=Q(status__in=VersionStatus.values), name="version_status_valid"),
            models.CheckConstraint(
                condition=Q(classification__in=Classification.values), name="version_classification_valid"
            ),
            models.CheckConstraint(
                condition=Q(change_type__in=ChangeType.values), name="version_change_valid"
            ),
            models.CheckConstraint(condition=Q(content_hash__regex=HEX64), name="version_content_hash_hex"),
            models.CheckConstraint(
                condition=Q(reviewed_hash__isnull=True) | Q(reviewed_hash__regex=HEX64),
                name="version_reviewed_hash_hex",
            ),
            models.CheckConstraint(
                condition=Q(approved_hash__isnull=True) | Q(approved_hash__regex=HEX64),
                name="version_approved_hash_hex",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=["APPROVED", "PUBLISHED", "EFFECTIVE", "SUPERSEDED"])
                | (Q(approved_hash__isnull=False) & Q(approved_at__isnull=False)),
                name="version_approved_requires_hash",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=["PUBLISHED", "EFFECTIVE", "SUPERSEDED"])
                | Q(effective_date__isnull=False),
                name="version_published_requires_date",
            ),
            models.CheckConstraint(
                condition=Q(change_type="INITIAL") | ~Q(change_reason=""), name="version_reason_required"
            ),
            models.CheckConstraint(
                condition=Q(superseded_by__isnull=True) | ~Q(superseded_by=F("id")),
                name="version_not_self_superseded",
            ),
        ]
        indexes = [models.Index(fields=["policy", "status"], name="ix_version_policy_status")]

    def __str__(self) -> str:
        return f"{self.policy.code} v{self.label}"

    @property
    def label(self) -> str:
        return f"{self.major}.{self.minor}"

    @property
    def is_editable(self) -> bool:
        return self.status in EDITABLE_STATUSES

    def delete(self, *args, **kwargs):
        raise NotImplementedError("Policy versions are never deleted (BR-02.01)")


class PolicyVersionContributor(models.Model):
    version = models.ForeignKey(PolicyVersion, on_delete=models.PROTECT, related_name="contributors")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    first_edited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["version", "user"], name="uq_version_contributor")]

    def __str__(self) -> str:
        return f"{self.version_id}:{self.user_id}"


class StoredFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sha256 = models.CharField(max_length=64, unique=True)
    size = models.PositiveBigIntegerField()
    content_type = models.CharField(max_length=100)
    storage_path = models.CharField(max_length=255, unique=True)
    uploaded_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        constraints = [
            models.CheckConstraint(
                condition=Q(size__gt=0) & Q(size__lte=10 * 1024 * 1024), name="file_size_ok"
            ),
            models.CheckConstraint(condition=Q(sha256__regex=HEX64), name="file_sha256_hex"),
            models.CheckConstraint(
                condition=Q(
                    content_type__in=[
                        "application/pdf",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    ]
                ),
                name="file_content_type_allowed",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.pk} ({self.sha256[:12]})"

    def delete(self, *args, **kwargs):
        raise NotImplementedError("Stored files are never deleted through the application")


class PolicyAttachment(models.Model):
    version = models.ForeignKey(PolicyVersion, on_delete=models.PROTECT, related_name="attachments")
    file = models.ForeignKey(StoredFile, on_delete=models.PROTECT, related_name="attachments")
    original_name = models.CharField(max_length=200)
    added_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["added_at", "id"]
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["version", "file"], name="uq_attachment_version_file")]

    def __str__(self) -> str:
        return self.original_name
