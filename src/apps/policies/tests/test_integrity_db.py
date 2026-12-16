"""DB-level protection of versions and hash canonicalisation (TC-VC-06/07/08/13, BR-02.*)."""

import unicodedata

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction

from apps.policies import services
from apps.policies.integrity import compute_content_hash
from apps.policies.models import Policy, PolicyAttachment, PolicyVersion, StoredFile

from .helpers import force_effective, force_status

pytestmark = pytest.mark.django_db


def _update(version, **fields):
    with transaction.atomic():
        PolicyVersion.objects.filter(pk=version.pk).update(**fields)


@pytest.mark.tc("TC-VC-07")
def test_content_frozen_once_submitted(make_policy):
    version = make_policy()
    _update(version, title="Sửa khi còn nháp")  # allowed in DRAFT
    for status in ("PENDING_REVIEW", "REVIEWED", "PENDING_APPROVAL", "REJECTED"):
        force_status(version, status)
        for column, value in (
            ("title", "x"),
            ("purpose", "x"),
            ("scope_text", "x"),
            ("content", "x"),
            ("classification", "PUBLIC"),
            ("minor", 5),
            ("content_hash", "a" * 64),
        ):
            with pytest.raises(DatabaseError):
                _update(version, **{column: value})
    version.refresh_from_db()
    assert version.title == "Sửa khi còn nháp"


@pytest.mark.tc("TC-VC-07")
def test_raw_sql_cannot_change_frozen_content(make_policy):
    version = make_policy()
    force_status(version, "PENDING_REVIEW")
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE policies_policyversion SET content = 'tampered' WHERE id = %s", [version.pk])
    version.refresh_from_db()
    assert version.content != "tampered"


def test_revision_required_is_editable_again(make_policy):
    version = make_policy()
    force_status(version, "REVISION_REQUIRED")
    _update(version, content="đã chỉnh sửa")
    version.refresh_from_db()
    assert version.content == "đã chỉnh sửa"


def test_approval_columns_change_only_on_approval(make_policy, approver1):
    version = make_policy()
    with pytest.raises(DatabaseError):
        _update(version, approved_hash="b" * 64)
    force_status(version, "PENDING_APPROVAL")
    with pytest.raises(DatabaseError):  # not a transition to APPROVED
        _update(version, approved_by=approver1)
    force_effective(version, approver1)
    version.refresh_from_db()
    assert version.approved_hash == version.content_hash
    with pytest.raises(DatabaseError):  # no rewriting afterwards
        _update(version, approved_hash="c" * 64)


def test_reviewed_hash_rules(make_policy):
    version = make_policy()
    with pytest.raises(DatabaseError):
        _update(version, reviewed_hash="d" * 64)  # cannot be set outside PENDING_REVIEW -> REVIEWED
    force_status(version, "PENDING_REVIEW")
    _update(version, status="REVIEWED", reviewed_hash="d" * 64)
    with pytest.raises(DatabaseError):
        _update(version, reviewed_hash=None)  # cleared only when returning to DRAFT
    _update(version, status="DRAFT", reviewed_hash=None)


@pytest.mark.tc("TC-VC-06")
def test_nothing_is_ever_deleted(make_policy, author1):
    version = make_policy()
    with pytest.raises(NotImplementedError):
        version.delete()
    with pytest.raises(NotImplementedError):
        version.policy.delete()
    for model, pk in ((PolicyVersion, version.pk), (Policy, version.policy_id)):
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.filter(pk=pk).delete()
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM {model._meta.db_table} WHERE id = %s", [pk])  # noqa: S608


def test_attachment_changes_blocked_after_submission(make_policy, author1, tmp_path):
    from django.core.files.uploadedfile import SimpleUploadedFile

    version = make_policy()
    attachment = services.add_attachment(author1, version, SimpleUploadedFile("a.pdf", b"%PDF-1.4 test"))
    stored = attachment.file
    force_status(version, "PENDING_REVIEW")
    with pytest.raises(DatabaseError), transaction.atomic():
        attachment.delete()
    other = StoredFile.objects.create(
        sha256="e" * 64,
        size=3,
        content_type="application/pdf",
        storage_path="zz/zz/other.bin",
        uploaded_by=author1,
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        PolicyAttachment.objects.create(version=version, file=other, original_name="b.pdf", added_by=author1)
    assert PolicyAttachment.objects.filter(version=version, file=stored).exists()
    with pytest.raises(NotImplementedError):
        stored.delete()


@pytest.mark.tc("TC-VC-13")
def test_one_effective_and_one_in_progress_per_policy(make_policy, approver1):
    version = make_policy()
    with pytest.raises(IntegrityError), transaction.atomic():  # second in-progress version
        PolicyVersion.objects.create(
            policy=version.policy,
            major=1,
            minor=1,
            title="t",
            purpose="p",
            scope_text="s",
            content="c",
            content_hash="a" * 64,
            created_by=version.created_by,
            change_type="MINOR",
            change_reason="r",
        )
    force_effective(version, approver1)
    second = PolicyVersion.objects.create(
        policy=version.policy,
        major=1,
        minor=1,
        title="t",
        purpose="p",
        scope_text="s",
        content="c",
        content_hash="a" * 64,
        created_by=version.created_by,
        change_type="MINOR",
        change_reason="r",
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        PolicyVersion.objects.filter(pk=second.pk).update(
            status="EFFECTIVE",
            approved_hash="a" * 64,
            approved_at=version.approved_at,
            effective_date=version.effective_date,
        )


def test_check_constraints(make_policy):
    version = make_policy()
    for fields in ({"content_hash": "XYZ"}, {"classification": "SECRET"}, {"major": 0}, {"status": "BOGUS"}):
        with pytest.raises(IntegrityError), transaction.atomic():
            PolicyVersion.objects.filter(pk=version.pk).update(**fields)
    with pytest.raises(IntegrityError), transaction.atomic():
        Policy.objects.filter(pk=version.policy_id).update(review_cycle_months=5)
    with pytest.raises(IntegrityError), transaction.atomic():  # ACTIVE requires a current version
        Policy.objects.filter(pk=version.policy_id).update(status="ACTIVE")
    with pytest.raises(IntegrityError), transaction.atomic():  # reason mandatory for non-initial versions
        PolicyVersion.objects.filter(pk=version.pk).update(change_type="MINOR", change_reason="")


def test_policy_code_is_immutable(make_policy):
    policy = make_policy().policy
    policy.code = "POL-999"
    with pytest.raises(ValueError):
        policy.save()


@pytest.mark.tc("TC-VC-08")
def test_canonical_hash_is_stable_and_sensitive(make_policy):
    version = make_policy()
    base = compute_content_hash(version)
    assert len(base) == 64 and base == version.content_hash

    version.title = unicodedata.normalize("NFD", version.title)  # NFC/NFD
    assert compute_content_hash(version) == base
    version.title = unicodedata.normalize("NFC", version.title)

    version.content = version.content.replace("\n", "\r\n") + "   \n\n"  # CRLF + trailing whitespace
    assert compute_content_hash(version) == base

    pairs = [("b.pdf", "2" * 64), ("a.pdf", "1" * 64)]
    assert compute_content_hash(version, pairs) == compute_content_hash(version, list(reversed(pairs)))
    assert compute_content_hash(version, pairs) != base

    version.content = version.content.replace("12", "13")  # one character
    assert compute_content_hash(version) != base
