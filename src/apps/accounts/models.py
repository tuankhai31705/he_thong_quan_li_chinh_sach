"""User and Department (DATABASE_DESIGN §3.1, §3.2).

Created in Phase 2 because AUTH_USER_MODEL must exist before the first migration.
Account management services, views and RBAC seed belong to Phase 3 (Module 01).
"""

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

department_code_validator = RegexValidator(r"^[A-Z0-9_]{2,20}$", "Mã gồm 2–20 ký tự A–Z, 0–9 hoặc _.")


class Department(models.Model):
    code = models.CharField("mã", max_length=20, unique=True, validators=[department_code_validator])
    name = models.CharField("tên phòng ban", max_length=150, unique=True)
    parent = models.ForeignKey(
        "self",
        verbose_name="phòng ban cha",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )
    is_active = models.BooleanField("đang hoạt động", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "phòng ban"
        verbose_name_plural = "phòng ban"
        permissions = [("manage_department", "Quản lý phòng ban")]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(parent=models.F("id")), name="department_not_own_parent"
            ),
        ]

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    email = models.EmailField("email")
    full_name = models.CharField("họ và tên", max_length=150)
    department = models.ForeignKey(
        Department,
        verbose_name="phòng ban",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="users",
    )
    job_title = models.CharField("chức danh", max_length=150, blank=True)
    phone = models.CharField("điện thoại", max_length=20, blank=True)
    is_locked = models.BooleanField("bị khóa", default=False)
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_reason = models.CharField(max_length=500, blank=True)
    must_change_password = models.BooleanField("phải đổi mật khẩu", default=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    is_system = models.BooleanField("tài khoản hệ thống", default=False)

    REQUIRED_FIELDS = ["email", "full_name"]

    class Meta:
        verbose_name = "người dùng"
        verbose_name_plural = "người dùng"
        permissions = [
            ("lock_user", "Khóa, mở khóa tài khoản và buộc đổi mật khẩu"),
            ("assign_role", "Gán và thu hồi vai trò"),
            ("manage_role", "Quản lý quyền của vai trò"),
        ]
        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_ci_unique"),
            models.CheckConstraint(
                condition=~(models.Q(is_system=True) & models.Q(is_active=True)),
                name="system_user_cannot_login",
            ),
        ]

    def __str__(self) -> str:
        return self.full_name or self.username
