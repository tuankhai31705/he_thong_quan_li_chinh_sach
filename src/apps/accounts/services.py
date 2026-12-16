"""Account, department and role services (Module 01, BR-01.01..07, SOD-05/06).

Every function re-checks the actor's permission (defence in depth), runs in one
transaction and records an audit event. Rule violations raise BusinessRuleViolation;
the caller records the DENIED event outside the rolled-back transaction
(see ``apps.core.audit_helpers.record_denied`` and ``_guarded``).
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import wraps

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone

from apps.audit.models import Category
from apps.audit.services import record_event
from apps.core.audit_helpers import record_denied
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import require_perm

from . import roles
from .forms import managed_permissions
from .models import Department

User = get_user_model()

PROFILE_FIELDS = ("full_name", "job_title", "phone")
ADMIN_EDITABLE_FIELDS = ("full_name", "email", "department", "job_title", "phone")


def _guarded(action: str, resource_type: str, category: str = Category.ADMIN):
    """Record a DENIED audit event when the wrapped service raises BusinessRuleViolation."""

    def decorator(func):
        @wraps(func)
        def wrapper(actor, target=None, *args, meta=None, **kwargs):
            try:
                return func(actor, target, *args, meta=meta, **kwargs)
            except BusinessRuleViolation as error:
                resource_id = getattr(target, "pk", target)
                record_denied(
                    category=category,
                    action=action,
                    actor=actor,
                    error=error,
                    meta=meta,
                    resource_type=resource_type,
                    resource_id=resource_id,
                )
                raise

        return wrapper

    return decorator


def _deny(code: str, message: str):
    raise BusinessRuleViolation(code, message)


def _locked_target(user_id: int):
    return User.objects.select_for_update().get(pk=user_id)


def _role_names(user) -> list[str]:
    return sorted(user.groups.values_list("name", flat=True))


def _active_admin_ids() -> set[int]:
    return set(
        User.objects.filter(
            groups__name=roles.ADMINISTRATOR, is_active=True, is_locked=False, is_system=False
        ).values_list("pk", flat=True)
    )


def _would_remove_last_admin(target) -> bool:
    admins = _active_admin_ids()
    return target.pk in admins and len(admins) == 1


def _serialize(value):
    if isinstance(value, Department):
        return value.code
    return value


def _diff(instance, fields: Iterable[str], before: dict) -> dict:
    changes = {}
    for name in fields:
        old, new = before[name], _serialize(getattr(instance, name))
        if old != new:
            changes[name] = {"old": old, "new": new}
    return changes


def _snapshot(instance, fields: Iterable[str]) -> dict:
    return {name: _serialize(getattr(instance, name)) for name in fields}


def end_user_sessions(user, keep_session_key: str | None = None) -> int:
    """Delete every stored session of ``user`` (BR-01.07, FR-01.10)."""
    removed = 0
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if session.session_key == keep_session_key:
            continue
        if str(session.get_decoded().get("_auth_user_id")) == str(user.pk):
            session.delete()
            removed += 1
    return removed


# ---------------------------------------------------------------- self-service


def update_profile(user, data: dict, *, meta=None):
    """FR-01.04: only full_name, job_title, phone; other keys are ignored (TH-09)."""
    with transaction.atomic():
        target = _locked_target(user.pk)
        before = _snapshot(target, PROFILE_FIELDS)
        for name in PROFILE_FIELDS:
            if name in data:
                setattr(target, name, data[name])
        target.clean_fields(exclude=[f.name for f in User._meta.fields if f.name not in PROFILE_FIELDS])
        target.save(update_fields=list(PROFILE_FIELDS))
        changes = _diff(target, PROFILE_FIELDS, before)
        record_event(
            category=Category.ADMIN,
            action="PROFILE_UPDATED",
            actor=user,
            resource_type="user",
            resource_id=target.pk,
            changes=changes,
            request_meta=meta,
        )
    return target


def password_changed(user, *, meta=None, keep_session_key: str | None = None):
    """Called after Django's PasswordChangeForm saved the new hash (FR-01.02)."""
    with transaction.atomic():
        target = _locked_target(user.pk)
        target.must_change_password = False
        target.password_changed_at = timezone.now()
        target.save(update_fields=["must_change_password", "password_changed_at"])
        ended = end_user_sessions(target, keep_session_key=keep_session_key)
        record_event(
            category=Category.AUTH,
            action="PASSWORD_CHANGED",
            actor=user,
            resource_type="user",
            resource_id=target.pk,
            changes={"other_logins_ended": ended},
            request_meta=meta,
        )
    return target


# ---------------------------------------------------------------- user management


def create_user(actor, data: dict, password: str, *, meta=None):
    """FR-01.03. New accounts always get the Employee role and must change password."""
    try:
        require_perm(actor, "accounts.add_user")
        with transaction.atomic():
            user = User(
                username=data["username"],
                full_name=data["full_name"],
                email=data["email"],
                department=data.get("department"),
                job_title=data.get("job_title", ""),
                phone=data.get("phone", ""),
                must_change_password=True,
            )
            user.set_password(password)
            user.full_clean()
            user.save()
            user.groups.add(Group.objects.get(name=roles.EMPLOYEE))
            record_event(
                category=Category.ADMIN,
                action="USER_CREATED",
                actor=actor,
                resource_type="user",
                resource_id=user.pk,
                changes={
                    "username": user.username,
                    **{k: _serialize(getattr(user, k)) for k in ADMIN_EDITABLE_FIELDS},
                    "roles": [roles.EMPLOYEE],
                },
                request_meta=meta,
            )
        return user
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.ADMIN,
            action="USER_CREATED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="user",
        )
        raise


@_guarded("USER_UPDATED", "user")
def update_user(actor, target, data: dict, *, meta=None):
    require_perm(actor, "accounts.change_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không được sửa tài khoản hệ thống.")
        before = _snapshot(user, ADMIN_EDITABLE_FIELDS)
        for name in ADMIN_EDITABLE_FIELDS:
            if name in data:
                setattr(user, name, data[name])
        user.full_clean(exclude=["password"])
        user.save(update_fields=list(ADMIN_EDITABLE_FIELDS))
        record_event(
            category=Category.ADMIN,
            action="USER_UPDATED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes=_diff(user, ADMIN_EDITABLE_FIELDS, before),
            request_meta=meta,
        )
    return user


@_guarded("USER_DEACTIVATED", "user")
def deactivate_user(actor, target, reason: str, *, meta=None):
    require_perm(actor, "accounts.change_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Không được tự vô hiệu hóa tài khoản của chính mình.")
        if user.is_system or not user.is_active:
            _deny(ErrorCode.CONFLICT, "Tài khoản đã ở trạng thái không hoạt động.")
        if _would_remove_last_admin(user):
            _deny(ErrorCode.CONFLICT, "Không thể vô hiệu hóa Administrator cuối cùng đang hoạt động.")
        user.is_active = False
        user.save(update_fields=["is_active"])
        ended = end_user_sessions(user)
        record_event(
            category=Category.ADMIN,
            action="USER_DEACTIVATED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes={"is_active": {"old": True, "new": False}, "reason": reason, "logins_ended": ended},
            request_meta=meta,
        )
    return user


@_guarded("USER_ACTIVATED", "user")
def activate_user(actor, target, *, meta=None):
    require_perm(actor, "accounts.change_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Không được tự kích hoạt tài khoản của chính mình.")
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không được kích hoạt tài khoản hệ thống.")
        if user.is_active:
            _deny(ErrorCode.CONFLICT, "Tài khoản đang hoạt động.")
        user.is_active = True
        user.save(update_fields=["is_active"])
        record_event(
            category=Category.ADMIN,
            action="USER_ACTIVATED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes={"is_active": {"old": False, "new": True}},
            request_meta=meta,
        )
    return user


@_guarded("ACCOUNT_LOCKED", "user", Category.AUTH)
def lock_user(actor, target, reason: str, *, meta=None):
    """FR-01.09 manual lock: effective immediately (sessions removed, backend refuses)."""
    require_perm(actor, "accounts.lock_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Không được tự khóa tài khoản của chính mình.")
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không được khóa tài khoản hệ thống.")
        if user.is_locked:
            _deny(ErrorCode.CONFLICT, "Tài khoản đã bị khóa.")
        if _would_remove_last_admin(user):
            _deny(ErrorCode.CONFLICT, "Không thể khóa Administrator cuối cùng đang hoạt động.")
        user.is_locked = True
        user.locked_at = timezone.now()
        user.locked_reason = reason[:500]
        user.save(update_fields=["is_locked", "locked_at", "locked_reason"])
        ended = end_user_sessions(user)
        record_event(
            category=Category.AUTH,
            action="ACCOUNT_LOCKED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes={"mechanism": "MANUAL", "reason": reason[:500], "logins_ended": ended},
            request_meta=meta,
        )
    return user


@_guarded("ACCOUNT_UNLOCKED", "user", Category.AUTH)
def unlock_user(actor, target, *, meta=None):
    """Clears the manual lock and any django-axes lockout for this username (SOD-05: not self)."""
    from axes.utils import reset as axes_reset

    require_perm(actor, "accounts.lock_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Không được tự mở khóa tài khoản của chính mình.")
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không được mở khóa tài khoản hệ thống.")
        was_locked = user.is_locked
        user.is_locked = False
        user.locked_at = None
        user.locked_reason = ""
        user.save(update_fields=["is_locked", "locked_at", "locked_reason"])
        cleared = axes_reset(username=user.username)
        if not was_locked and not cleared:
            _deny(ErrorCode.CONFLICT, "Tài khoản không bị khóa.")
        record_event(
            category=Category.AUTH,
            action="ACCOUNT_UNLOCKED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes={"manual_lock_cleared": was_locked, "auto_lockouts_cleared": cleared},
            request_meta=meta,
        )
    return user


@_guarded("PASSWORD_CHANGE_FORCED", "user", Category.AUTH)
def force_password_change(actor, target, *, meta=None):
    """FR-01.15: user must change password at next request."""
    require_perm(actor, "accounts.lock_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Hãy dùng chức năng đổi mật khẩu cho tài khoản của chính mình.")
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không áp dụng cho tài khoản hệ thống.")
        user.must_change_password = True
        user.save(update_fields=["must_change_password"])
        record_event(
            category=Category.AUTH,
            action="PASSWORD_CHANGE_FORCED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            request_meta=meta,
        )
    return user


@_guarded("PASSWORD_RESET_BY_ADMIN", "user", Category.AUTH)
def reset_password(actor, target, new_password: str, *, meta=None):
    """Admin sets a temporary password; the user must change it and all sessions end."""
    require_perm(actor, "accounts.lock_user")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Hãy dùng chức năng đổi mật khẩu cho tài khoản của chính mình.")
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không áp dụng cho tài khoản hệ thống.")
        user.set_password(new_password)
        user.must_change_password = True
        user.password_changed_at = timezone.now()
        user.save(update_fields=["password", "must_change_password", "password_changed_at"])
        ended = end_user_sessions(user)
        record_event(
            category=Category.AUTH,
            action="PASSWORD_RESET_BY_ADMIN",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes={"logins_ended": ended},
            request_meta=meta,
        )
    return user


# ---------------------------------------------------------------- roles


@_guarded("ROLE_ASSIGNED", "user")
def assign_roles(actor, target, groups: Iterable[Group], *, meta=None):
    """FR-01.08. BR-01.04/SOD-05 no self change; BR-01.05 keep one active Admin;
    SOD-06 Auditor not combined with Author/Reviewer/Approver; Employee always kept."""
    require_perm(actor, "accounts.assign_role")
    with transaction.atomic():
        user = _locked_target(target.pk)
        if user.pk == actor.pk:
            _deny(ErrorCode.SOD_VIOLATION, "Không được tự gán hoặc gỡ vai trò của chính mình.")
        if user.is_system:
            _deny(ErrorCode.PERMISSION_DENIED, "Không được gán vai trò cho tài khoản hệ thống.")
        new_names = {g.name for g in groups} | {roles.EMPLOYEE}
        unknown = new_names - set(Group.objects.filter(name__in=new_names).values_list("name", flat=True))
        if unknown:
            _deny(ErrorCode.VALIDATION_ERROR, "Vai trò không tồn tại.")
        if (
            settings.SOD_BLOCK_AUDITOR_COMBINATION
            and roles.AUDITOR in new_names
            and new_names & set(roles.AUDITOR_INCOMPATIBLE)
        ):
            _deny(
                ErrorCode.SOD_VIOLATION,
                "Kiểm toán viên không được kiêm Tác giả, Người thẩm định hoặc Người phê duyệt (SOD-06).",
            )
        old_names = set(_role_names(user))
        removes_admin = roles.ADMINISTRATOR in old_names and roles.ADMINISTRATOR not in new_names
        if removes_admin and _would_remove_last_admin(user):
            _deny(ErrorCode.CONFLICT, "Không thể gỡ vai trò của Administrator cuối cùng đang hoạt động.")
        if old_names == new_names:
            return user
        user.groups.set(Group.objects.filter(name__in=new_names))
        record_event(
            category=Category.ADMIN,
            action="ROLE_ASSIGNED",
            actor=actor,
            resource_type="user",
            resource_id=user.pk,
            changes={
                "roles": {"old": sorted(old_names), "new": sorted(new_names)},
                "added": sorted(new_names - old_names),
                "removed": sorted(old_names - new_names),
            },
            request_meta=meta,
        )
    return user


@_guarded("ROLE_PERMISSIONS_CHANGED", "role")
def set_role_permissions(actor, target: Group, permissions: Iterable[Permission], *, meta=None):
    """FR-01.06/07. SOD-05: nobody edits a role they hold. Only the managed catalogue."""
    require_perm(actor, "accounts.manage_role")
    with transaction.atomic():
        group = Group.objects.select_for_update().get(pk=target.pk)
        if actor.groups.filter(pk=group.pk).exists():
            _deny(ErrorCode.SOD_VIOLATION, "Không được sửa quyền của vai trò mà bạn đang giữ.")
        allowed = set(managed_permissions().values_list("pk", flat=True))
        new_ids = {p.pk for p in permissions}
        if not new_ids <= allowed:
            _deny(ErrorCode.VALIDATION_ERROR, "Có quyền không thuộc danh mục được phép cấu hình.")
        old = {
            f"{p.content_type.app_label}.{p.codename}": p.pk
            for p in group.permissions.select_related("content_type")
        }
        old_ids = set(old.values())
        # Permissions outside the managed catalogue are kept untouched.
        keep_ids = old_ids - allowed
        final_ids = new_ids | keep_ids
        if final_ids == old_ids:
            return group
        group.permissions.set(final_ids)
        label = {
            p.pk: f"{p.content_type.app_label}.{p.codename}"
            for p in Permission.objects.filter(pk__in=old_ids | final_ids).select_related("content_type")
        }
        record_event(
            category=Category.ADMIN,
            action="ROLE_PERMISSIONS_CHANGED",
            actor=actor,
            resource_type="role",
            resource_id=group.pk,
            changes={
                "role": group.name,
                "added": sorted(label[i] for i in final_ids - old_ids),
                "removed": sorted(label[i] for i in old_ids - final_ids),
            },
            request_meta=meta,
        )
    return group


# ---------------------------------------------------------------- departments

DEPARTMENT_FIELDS = ("code", "name", "parent")


def _check_no_cycle(department: Department, parent: Department | None) -> None:
    seen = set()
    node = parent
    while node is not None:
        if department.pk is not None and node.pk == department.pk:
            _deny(ErrorCode.VALIDATION_ERROR, "Phòng ban cha không hợp lệ (tạo vòng lặp).")
        if node.pk in seen:
            break
        seen.add(node.pk)
        node = node.parent


def create_department(actor, data: dict, *, meta=None):
    try:
        require_perm(actor, "accounts.manage_department")
        with transaction.atomic():
            dept = Department(code=data["code"], name=data["name"], parent=data.get("parent"))
            dept.full_clean()
            dept.save()
            record_event(
                category=Category.ADMIN,
                action="DEPARTMENT_CREATED",
                actor=actor,
                resource_type="department",
                resource_id=dept.pk,
                changes=_snapshot(dept, DEPARTMENT_FIELDS),
                request_meta=meta,
            )
        return dept
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.ADMIN,
            action="DEPARTMENT_CREATED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="department",
        )
        raise


@_guarded("DEPARTMENT_UPDATED", "department")
def update_department(actor, target: Department, data: dict, *, meta=None):
    require_perm(actor, "accounts.manage_department")
    with transaction.atomic():
        dept = Department.objects.select_for_update().get(pk=target.pk)
        before = _snapshot(dept, DEPARTMENT_FIELDS)
        if "parent" in data:
            _check_no_cycle(dept, data["parent"])
        for name in DEPARTMENT_FIELDS:
            if name in data:
                setattr(dept, name, data[name])
        dept.full_clean()
        dept.save()
        record_event(
            category=Category.ADMIN,
            action="DEPARTMENT_UPDATED",
            actor=actor,
            resource_type="department",
            resource_id=dept.pk,
            changes=_diff(dept, DEPARTMENT_FIELDS, before),
            request_meta=meta,
        )
    return dept


@_guarded("DEPARTMENT_STATUS_CHANGED", "department")
def set_department_active(actor, target: Department, active: bool, *, meta=None):
    """Deactivation keeps users and policies linked (no deletion, TC-UA-23)."""
    require_perm(actor, "accounts.manage_department")
    with transaction.atomic():
        dept = Department.objects.select_for_update().get(pk=target.pk)
        if dept.is_active == active:
            _deny(ErrorCode.CONFLICT, "Phòng ban đã ở trạng thái này.")
        if not active and dept.children.filter(is_active=True).exists():
            _deny(ErrorCode.CONFLICT, "Hãy ngừng hoạt động các phòng ban con trước.")
        if active and dept.parent_id and not dept.parent.is_active:
            _deny(ErrorCode.CONFLICT, "Phòng ban cha đang ngừng hoạt động.")
        dept.is_active = active
        dept.save(update_fields=["is_active", "updated_at"])
        record_event(
            category=Category.ADMIN,
            action="DEPARTMENT_ACTIVATED" if active else "DEPARTMENT_DEACTIVATED",
            actor=actor,
            resource_type="department",
            resource_id=dept.pk,
            changes={"is_active": {"old": not active, "new": active}},
            request_meta=meta,
        )
    return dept
