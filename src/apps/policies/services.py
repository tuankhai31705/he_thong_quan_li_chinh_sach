"""Policy authoring services (FR-02, T01/T02 of WORKFLOW_DESIGN, BR-02.*).

T01 (create) and T02 (save draft) do not change `status` of an existing object, so they
live here; every status transition goes through the Workflow Engine (Phase 5), which
will also write the WorkflowTransition history for T01. Each service re-checks RBAC and
object-level rules, runs in one transaction and writes an audit event; rule violations
raise BusinessRuleViolation and are audited as DENIED outside the transaction.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F

from apps.audit.models import Category
from apps.audit.services import record_event
from apps.core.audit_helpers import denied_on_violation, record_denied
from apps.core.exceptions import BusinessRuleViolation, ErrorCode
from apps.core.permissions import require_perm
from apps.workflow.history import record_transition

from . import selectors, uploads
from .integrity import compute_content_hash
from .models import (
    IN_PROGRESS_STATUSES,
    ChangeType,
    Policy,
    PolicyAttachment,
    PolicyCategory,
    PolicyStatus,
    PolicyVersion,
    PolicyVersionContributor,
    StoredFile,
    VersionStatus,
)
from .rendering import has_pathological_block

User = get_user_model()

CONTENT_FIELDS = ("title", "purpose", "scope_text", "content", "classification")
METADATA_FIELDS = ("category", "owner", "owner_department", "applies_to_all", "review_cycle_months")


def _deny(code, message):
    raise BusinessRuleViolation(code, message)


def _val(value):
    return getattr(value, "code", None) or getattr(value, "username", None) or value


def _add_contributor(version, user):
    PolicyVersionContributor.objects.get_or_create(version=version, user=user)


def _rehash(version) -> None:
    version.content_hash = compute_content_hash(version)
    version.save(update_fields=["content_hash", "updated_at"])


def _check_renderable(content) -> None:
    """Review finding R-02: refuse Markdown that would make the renderer quadratic (CPU DoS)."""
    if content is not None and has_pathological_block(content):
        _deny(
            ErrorCode.VALIDATION_ERROR,
            "Nội dung có quá nhiều liên kết/dấu ngoặc vuông trong một đoạn hoặc toàn văn; hãy rút gọn.",
        )


def _validate_scope(applies_to_all: bool, departments) -> None:
    if not applies_to_all and not list(departments):
        _deny(ErrorCode.VALIDATION_ERROR, "Chọn ít nhất một phòng ban áp dụng hoặc áp dụng toàn tổ chức.")


# ------------------------------------------------------------------ T01 create


def create_policy(actor, data: dict, *, meta=None) -> PolicyVersion:
    """T01: Policy (DRAFT) + version 1.0 (DRAFT). `data` keys: code, category, owner_department,
    applies_to_all, scope_departments, review_cycle_months, title, purpose, scope_text, content,
    classification. The creator is the initial owner."""
    try:
        require_perm(actor, "policies.add_policy")
        _check_renderable(data.get("content"))
        _validate_scope(data["applies_to_all"], data.get("scope_departments", []))
        if not data["category"].is_active:
            _deny(ErrorCode.VALIDATION_ERROR, "Danh mục đã ngừng sử dụng.")
        with transaction.atomic():
            policy = Policy(
                code=data["code"],
                category=data["category"],
                owner=actor,
                owner_department=data["owner_department"],
                applies_to_all=data["applies_to_all"],
                review_cycle_months=data["review_cycle_months"],
                created_by=actor,
            )
            policy.full_clean(exclude=["status", "current_version"])
            try:
                with transaction.atomic():
                    policy.save()
            except IntegrityError as exc:
                raise BusinessRuleViolation(ErrorCode.CONFLICT, "Mã chính sách đã tồn tại.") from exc
            policy.scope_departments.set(data.get("scope_departments", []))
            version = PolicyVersion(
                policy=policy,
                major=1,
                minor=0,
                title=data["title"],
                purpose=data["purpose"],
                scope_text=data["scope_text"],
                content=data["content"],
                classification=data["classification"],
                change_type=ChangeType.INITIAL,
                created_by=actor,
                content_hash="0" * 64,
            )
            version.full_clean(exclude=["content_hash", "status", "created_by"])
            version.save()
            _rehash(version)
            _add_contributor(version, actor)
            record_transition(
                version=version,
                action="create_policy",
                from_status="",
                to_status=VersionStatus.DRAFT,
                actor=actor,
            )
            record_event(
                category=Category.POLICY,
                action="POLICY_CREATED",
                actor=actor,
                resource_type="policy",
                resource_id=policy.pk,
                policy_version_id=version.pk,
                after_state=PolicyStatus.DRAFT,
                changes={
                    "code": policy.code,
                    "category": policy.category.code,
                    "owner_department": policy.owner_department.code,
                    "applies_to_all": policy.applies_to_all,
                },
                request_meta=meta,
            )
            record_event(
                category=Category.POLICY,
                action="VERSION_CREATED",
                actor=actor,
                resource_type="policy_version",
                resource_id=version.pk,
                policy_version_id=version.pk,
                after_state=VersionStatus.DRAFT,
                changes={"version": version.label, "content_hash": version.content_hash},
                request_meta=meta,
            )
        return version
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.POLICY,
            action="POLICY_CREATED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="policy",
        )
        raise


# ------------------------------------------------------------------ T02 save draft


def _check_can_edit(actor, version) -> None:
    require_perm(actor, "policies.change_policyversion")
    if not selectors.is_author_or_owner(actor, version):
        _deny(ErrorCode.PERMISSION_DENIED, "Chỉ tác giả hoặc người phụ trách mới được sửa bản nháp.")
    if not version.is_editable:
        _deny(ErrorCode.INVALID_TRANSITION, "Phiên bản đã nộp thẩm định, không thể sửa nội dung.")


@denied_on_violation("VERSION_UPDATED", "policy_version", Category.POLICY, policy_version_arg=True)
def save_draft(actor, version, data: dict, lock_version: int, *, meta=None) -> PolicyVersion:
    with transaction.atomic():
        locked = PolicyVersion.objects.select_for_update().select_related("policy").get(pk=version.pk)
        _check_can_edit(actor, locked)
        if locked.lock_version != lock_version:
            _deny(
                ErrorCode.STALE_LOCK,
                "Bản nháp đã được người khác cập nhật. Hãy tải lại trang và áp dụng lại thay đổi.",
            )
        _check_renderable(data.get("content"))
        changed = [f for f in CONTENT_FIELDS if f in data and getattr(locked, f) != data[f]]
        for f in changed:
            setattr(locked, f, data[f])
        locked.full_clean(exclude=["content_hash", "status", "created_by"])
        locked.lock_version = F("lock_version") + 1
        locked.save()
        locked.refresh_from_db()
        _rehash(locked)
        _add_contributor(locked, actor)
        record_event(
            category=Category.POLICY,
            action="VERSION_UPDATED",
            actor=actor,
            resource_type="policy_version",
            resource_id=locked.pk,
            policy_version_id=locked.pk,
            changes={
                "fields": changed,
                "content_hash": locked.content_hash,
                "lock_version": locked.lock_version,
            },
            request_meta=meta,
        )
    return locked


# ------------------------------------------------------------------ metadata


@denied_on_violation("POLICY_METADATA_UPDATED", "policy", Category.POLICY)
def update_policy_metadata(actor, policy, data: dict, *, meta=None) -> Policy:
    """FR-02.09/10. The owner (with change_policy_metadata) or anyone holding manage_any_policy."""
    with transaction.atomic():
        locked = Policy.objects.select_for_update().get(pk=policy.pk)
        is_owner = locked.owner_id == actor.pk and actor.has_perm("policies.change_policy_metadata")
        if not (is_owner or actor.has_perm("policies.manage_any_policy")):
            _deny(ErrorCode.PERMISSION_DENIED, "Bạn không có quyền sửa thông tin chung của chính sách này.")
        scope = list(data.get("scope_departments", locked.scope_departments.all()))
        _validate_scope(data.get("applies_to_all", locked.applies_to_all), scope)
        new_owner = data.get("owner")
        owner_changes = new_owner is not None and new_owner.pk != locked.owner_id
        if owner_changes and not selectors.eligible_owners().filter(pk=new_owner.pk).exists():
            _deny(ErrorCode.VALIDATION_ERROR, "Người phụ trách mới phải là tác giả đang hoạt động.")
        before = {f: _val(getattr(locked, f)) for f in METADATA_FIELDS}
        before_scope = sorted(d.code for d in locked.scope_departments.all())
        for f in METADATA_FIELDS:
            if f in data:
                setattr(locked, f, data[f])
        locked.full_clean(exclude=["status", "current_version", "code"])
        locked.save()
        if "scope_departments" in data:
            locked.scope_departments.set(data["scope_departments"])
        changes = {
            f: {"old": before[f], "new": _val(getattr(locked, f))}
            for f in METADATA_FIELDS
            if before[f] != _val(getattr(locked, f))
        }
        after_scope = sorted(d.code for d in locked.scope_departments.all())
        if before_scope != after_scope:
            changes["scope_departments"] = {"old": before_scope, "new": after_scope}
        if changes:
            record_event(
                category=Category.POLICY,
                action="POLICY_METADATA_UPDATED",
                actor=actor,
                resource_type="policy",
                resource_id=locked.pk,
                changes=changes,
                request_meta=meta,
            )
    return locked


# ------------------------------------------------------------------ categories


def create_category(actor, data: dict, *, meta=None) -> PolicyCategory:
    try:
        require_perm(actor, "policies.manage_category")
        with transaction.atomic():
            category = PolicyCategory(
                code=data["code"], name=data["name"], description=data.get("description", "")
            )
            category.full_clean()
            category.save()
            record_event(
                category=Category.POLICY,
                action="CATEGORY_CREATED",
                actor=actor,
                resource_type="policy_category",
                resource_id=category.pk,
                changes={"code": category.code, "name": category.name},
                request_meta=meta,
            )
        return category
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.POLICY,
            action="CATEGORY_CREATED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="policy_category",
        )
        raise


@denied_on_violation("CATEGORY_UPDATED", "policy_category", Category.POLICY)
def update_category(actor, target, data: dict, *, meta=None) -> PolicyCategory:
    require_perm(actor, "policies.manage_category")
    with transaction.atomic():
        category = PolicyCategory.objects.select_for_update().get(pk=target.pk)
        before = {f: getattr(category, f) for f in ("code", "name", "description")}
        for f in before:
            if f in data:
                setattr(category, f, data[f])
        category.full_clean()
        category.save()
        changes = {
            f: {"old": before[f], "new": getattr(category, f)}
            for f in before
            if before[f] != getattr(category, f)
        }
        if changes:
            record_event(
                category=Category.POLICY,
                action="CATEGORY_UPDATED",
                actor=actor,
                resource_type="policy_category",
                resource_id=category.pk,
                changes=changes,
                request_meta=meta,
            )
    return category


@denied_on_violation("CATEGORY_STATUS_CHANGED", "policy_category", Category.POLICY)
def set_category_active(actor, target, active: bool, *, meta=None) -> PolicyCategory:
    """Deactivating keeps policies that already use the category (no deletion)."""
    require_perm(actor, "policies.manage_category")
    with transaction.atomic():
        category = PolicyCategory.objects.select_for_update().get(pk=target.pk)
        if category.is_active == active:
            _deny(ErrorCode.CONFLICT, "Danh mục đã ở trạng thái này.")
        category.is_active = active
        category.save(update_fields=["is_active"])
        record_event(
            category=Category.POLICY,
            action="CATEGORY_ACTIVATED" if active else "CATEGORY_DEACTIVATED",
            actor=actor,
            resource_type="policy_category",
            resource_id=category.pk,
            changes={"is_active": {"old": not active, "new": active}},
            request_meta=meta,
        )
    return category


# ------------------------------------------------------------------ attachments


def add_attachment(actor, version, uploaded, *, meta=None) -> PolicyAttachment:
    """FR-02.05. Rejections are audited as ATTACHMENT_REJECTED and leave nothing on disk."""
    try:
        with transaction.atomic():
            locked = PolicyVersion.objects.select_for_update().select_related("policy").get(pk=version.pk)
            _check_can_edit(actor, locked)
            if locked.attachments.count() >= uploads.MAX_FILES_PER_VERSION:
                raise uploads.UploadRejected("TOO_MANY_FILES", "Mỗi phiên bản tối đa 5 tệp đính kèm.")
            valid = uploads.validate_upload(uploaded)
            stored = StoredFile.objects.filter(sha256=valid.sha256).first()
            if stored is None:
                path = uploads.store_bytes(valid.data)
                stored = StoredFile.objects.create(
                    sha256=valid.sha256,
                    size=valid.size,
                    content_type=valid.content_type,
                    storage_path=path,
                    uploaded_by=actor,
                )
            if locked.attachments.filter(file=stored).exists():
                raise uploads.UploadRejected("DUPLICATE", "Tệp này đã được đính kèm vào phiên bản.")
            attachment = PolicyAttachment.objects.create(
                version=locked, file=stored, original_name=valid.display_name, added_by=actor
            )
            _rehash(locked)
            _add_contributor(locked, actor)
            record_event(
                category=Category.POLICY,
                action="ATTACHMENT_UPLOADED",
                actor=actor,
                resource_type="attachment",
                resource_id=attachment.pk,
                policy_version_id=locked.pk,
                changes={
                    "name": attachment.original_name,
                    "sha256": stored.sha256,
                    "size": stored.size,
                    "content_hash": locked.content_hash,
                },
                request_meta=meta,
            )
        return attachment
    except uploads.UploadRejected as rejected:
        record_event(
            category=Category.POLICY,
            action="ATTACHMENT_REJECTED",
            result="FAILURE",
            actor=actor,
            resource_type="policy_version",
            resource_id=version.pk,
            policy_version_id=version.pk,
            changes={"name": uploads.display_name(getattr(uploaded, "name", ""))},
            failure_reason=rejected.reason_code,
            request_meta=meta,
        )
        raise BusinessRuleViolation(ErrorCode.VALIDATION_ERROR, rejected.message) from rejected
    except BusinessRuleViolation as error:
        record_denied(
            category=Category.POLICY,
            action="ATTACHMENT_UPLOADED",
            actor=actor,
            error=error,
            meta=meta,
            resource_type="policy_version",
            resource_id=version.pk,
            policy_version_id=version.pk,
        )
        raise


@denied_on_violation("ATTACHMENT_REMOVED", "attachment", Category.POLICY)
def remove_attachment(actor, attachment, *, meta=None) -> None:
    """Unlinks from a draft; the stored file stays (never deleted through the application)."""
    with transaction.atomic():
        locked = (
            PolicyVersion.objects.select_for_update().select_related("policy").get(pk=attachment.version_id)
        )
        _check_can_edit(actor, locked)
        info = {"name": attachment.original_name, "sha256": attachment.file.sha256}
        attachment_id = attachment.pk
        attachment.delete()
        _rehash(locked)
        record_event(
            category=Category.POLICY,
            action="ATTACHMENT_REMOVED",
            actor=actor,
            resource_type="attachment",
            resource_id=attachment_id,
            policy_version_id=locked.pk,
            changes={**info, "content_hash": locked.content_hash},
            request_meta=meta,
        )


# ------------------------------------------------------------------ T16 new version


def _next_numbers(policy, change_type: str) -> tuple[int, int]:
    latest = policy.versions.order_by("-major", "-minor").first()
    if latest is None:
        return 1, 0
    if change_type == ChangeType.MAJOR:
        return latest.major + 1, 0
    return latest.major, latest.minor + 1


def _source_version(policy):
    """BR-06.02: the EFFECTIVE version when there is one, otherwise the newest non-discarded one."""
    if policy.current_version_id:
        return policy.current_version
    return (
        policy.versions.exclude(status=VersionStatus.DISCARDED).order_by("-major", "-minor").first()
        or policy.versions.order_by("-major", "-minor").first()
    )


@denied_on_violation("VERSION_CREATED", "policy", Category.POLICY)
def create_new_version(
    actor, policy, change_type: str, reason: str, *, review_result=None, meta=None
) -> PolicyVersion:
    """T16 (FR-05.01/02/05): copy the current content into a new DRAFT version. The EFFECTIVE
    version stays in force while the new one goes through review and approval (BR-06.02)."""
    require_perm(actor, "policies.add_policyversion")
    if change_type not in (ChangeType.MINOR, ChangeType.MAJOR):
        _deny(ErrorCode.VALIDATION_ERROR, "Loại thay đổi phải là điều chỉnh nhỏ hoặc thay đổi lớn.")
    reason = (reason or "").strip()
    if not reason:
        _deny(ErrorCode.VALIDATION_ERROR, "Lý do thay đổi là bắt buộc.")
    if len(reason) > 2000:
        _deny(ErrorCode.VALIDATION_ERROR, "Lý do thay đổi tối đa 2000 ký tự.")
    with transaction.atomic():
        locked = (
            Policy.objects.select_for_update(of=("self",)).select_related("current_version").get(pk=policy.pk)
        )
        if actor.pk not in (locked.owner_id, locked.created_by_id) and not actor.has_perm(
            "policies.manage_any_policy"
        ):
            _deny(ErrorCode.PERMISSION_DENIED, "Chỉ người phụ trách chính sách mới tạo được phiên bản mới.")
        if locked.status in (PolicyStatus.WITHDRAWN, PolicyStatus.ARCHIVED):
            _deny(ErrorCode.INVALID_TRANSITION, "Chính sách đã thu hồi/lưu trữ, không tạo phiên bản mới.")
        if locked.versions.filter(status__in=IN_PROGRESS_STATUSES).exists():
            _deny(ErrorCode.IN_PROGRESS_EXISTS, "Chính sách đang có phiên bản đang soạn hoặc chờ xử lý.")
        if review_result is not None and (
            review_result.task.policy_id != locked.pk
            or review_result.outcome != "UPDATE_REQUIRED"
            or PolicyVersion.objects.filter(review_result=review_result).exists()
        ):
            _deny(
                ErrorCode.VALIDATION_ERROR, "Kết quả rà soát không hợp lệ hoặc đã được dùng để tạo phiên bản."
            )
        source = _source_version(locked)
        if source is None:
            _deny(ErrorCode.INVALID_TRANSITION, "Chính sách chưa có phiên bản nào để sao chép.")
        major, minor = _next_numbers(locked, change_type)
        version = PolicyVersion(
            policy=locked,
            major=major,
            minor=minor,
            title=source.title,
            purpose=source.purpose,
            scope_text=source.scope_text,
            content=source.content,
            classification=source.classification,
            change_type=change_type,
            change_reason=reason,
            based_on=source,
            review_result=review_result,
            created_by=actor,
            content_hash="0" * 64,
        )
        version.full_clean(exclude=["content_hash", "status", "created_by"])
        try:
            with transaction.atomic():
                version.save()
        except IntegrityError as exc:  # unique number / single in-progress version under a race
            raise BusinessRuleViolation(
                ErrorCode.IN_PROGRESS_EXISTS, "Chính sách vừa có phiên bản mới được tạo bởi người khác."
            ) from exc
        PolicyAttachment.objects.bulk_create(
            PolicyAttachment(version=version, file=a.file, original_name=a.original_name, added_by=actor)
            for a in source.attachments.select_related("file")
        )
        _rehash(version)
        _add_contributor(version, actor)
        record_transition(
            version=version,
            action="new_version",
            from_status="",
            to_status=VersionStatus.DRAFT,
            actor=actor,
            comment=reason,
        )
        record_event(
            category=Category.POLICY,
            action="VERSION_CREATED",
            actor=actor,
            resource_type="policy_version",
            resource_id=version.pk,
            policy_version_id=version.pk,
            after_state=VersionStatus.DRAFT,
            changes={
                "transition": "T16",
                "version": version.label,
                "based_on": source.label,
                "change_type": change_type,
                "content_hash": version.content_hash,
                **({"review_result": review_result.pk} if review_result else {}),
            },
            request_meta=meta,
        )
    return version
