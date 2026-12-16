"""Safe upload/download: TC-WF-25, TC-WF-26, TC-UA-18, TH-21/22/27."""

import hashlib
import io
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessRuleViolation
from apps.policies import services
from apps.policies.models import PolicyAttachment, StoredFile

from .helpers import force_effective, force_status

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _last(action):
    return AuditLog.objects.filter(action=action).order_by("-sequence").first()


def make_docx(extra: dict | None = None, *, minimal=True) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if minimal:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("word/document.xml", "<w:document/>")
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buf.getvalue()


PDF = b"%PDF-1.4\n" + b"0" * 1000
DOCX_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def files_on_disk(root):
    return [p for p in root.rglob("*") if p.is_file()]


def upload(client, version, name, data):
    return client.post(f"/versions/{version.pk}/attachments/", {"file": SimpleUploadedFile(name, data)})


@pytest.mark.tc("TC-WF-25")
def test_valid_pdf_and_docx_are_stored_privately(author1, make_policy, private_media):
    version = make_policy()
    c = _client(author1)
    docx = make_docx()
    assert upload(c, version, "Quy trình.pdf", PDF).status_code == 302
    assert upload(c, version, "mau.DOCX", docx).status_code == 302
    atts = {a.original_name: a for a in version.attachments.select_related("file")}
    assert set(atts) == {"Quy_trình.pdf", "mau.DOCX"}
    pdf = atts["Quy_trình.pdf"].file
    assert pdf.sha256 == hashlib.sha256(PDF).hexdigest() and pdf.size == len(PDF)
    assert atts["mau.DOCX"].file.content_type == DOCX_CT
    paths = files_on_disk(private_media)
    assert len(paths) == 2
    for stored in StoredFile.objects.all():
        assert stored.storage_path.endswith(".bin") and "Quy" not in stored.storage_path
        assert stored.storage_path.count("/") == 2 and (private_media / stored.storage_path).exists()
    assert _last("ATTACHMENT_UPLOADED").changes["sha256"]
    version.refresh_from_db()
    from apps.policies.integrity import compute_content_hash

    assert version.content_hash == compute_content_hash(version)  # hash covers attachments


def _bomb():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
        z.writestr("word/big.bin", b"\0" * (30 * 1024 * 1024))
    return buf.getvalue()


@pytest.mark.tc("TC-WF-26")
@pytest.mark.parametrize(
    "name,data,reason",
    [
        ("tro-choi.pdf", b"MZ\x90\x00" + b"\0" * 100, "BAD_SIGNATURE"),  # exe renamed .pdf
        ("macro.docx", make_docx({"word/vbaProject.bin": b"x"}), "MACRO_PRESENT"),
        ("bomb.docx", _bomb(), "ZIP_BOMB"),
        ("traversal.docx", make_docx({"../evil.txt": b"x"}), "ZIP_UNSAFE_PATH"),
        ("not-docx.docx", b"PK\x03\x04 garbage", "NOT_DOCX"),
        ("empty-zip.docx", make_docx(minimal=False), "NOT_DOCX"),
        ("trang.html", b"<html><script>1</script></html>", "BAD_EXTENSION"),
        ("shell.pdf.exe", PDF, "BAD_EXTENSION"),
        ("rong.pdf", b"", "EMPTY"),
    ],
)
def test_malicious_uploads_are_rejected(author1, make_policy, private_media, name, data, reason):
    version = make_policy()
    r = upload(_client(author1), version, name, data)
    assert r.status_code == 302
    assert not PolicyAttachment.objects.exists() and not StoredFile.objects.exists()
    assert files_on_disk(private_media) == []
    entry = _last("ATTACHMENT_REJECTED")
    assert entry.failure_reason == reason and entry.policy_version_id == version.pk


@pytest.mark.tc("TC-WF-26")
def test_oversize_file_rejected(author1, make_policy, private_media, settings):
    settings.MAX_ATTACHMENT_SIZE = 1024
    version = make_policy()
    upload(_client(author1), version, "big.pdf", b"%PDF-" + b"0" * 2000)
    assert _last("ATTACHMENT_REJECTED").failure_reason == "TOO_LARGE" and files_on_disk(private_media) == []


@pytest.mark.tc("TC-WF-26")
def test_client_path_in_filename_never_reaches_disk(author1, make_policy, private_media):
    """Django strips directories from the client name; we additionally store under a UUID path.
    Variant of the TC: the file is accepted under a sanitised display name instead of rejected."""
    version = make_policy()
    upload(_client(author1), version, "../../x.pdf", PDF)
    attachment = version.attachments.get()
    assert attachment.original_name == "x.pdf"
    stored = attachment.file.storage_path
    assert ".." not in stored and "x.pdf" not in stored
    assert (private_media / stored).resolve().is_relative_to(private_media.resolve())


def test_at_most_five_attachments_and_no_duplicates(author1, make_policy):
    version = make_policy()
    for i in range(5):
        services.add_attachment(author1, version, SimpleUploadedFile(f"f{i}.pdf", PDF + bytes([i])))
    with pytest.raises(Exception) as exc:
        services.add_attachment(author1, version, SimpleUploadedFile("sixth.pdf", PDF + b"x"))
    assert "5" in exc.value.message
    version2 = make_policy(code="POL-102")
    with pytest.raises(BusinessRuleViolation):
        services.add_attachment(author1, version, SimpleUploadedFile("again.pdf", PDF + bytes([0])))
    # the same bytes may be attached to another policy: one StoredFile, two links
    services.add_attachment(author1, version2, SimpleUploadedFile("shared.pdf", PDF + bytes([0])))
    assert StoredFile.objects.filter(sha256=hashlib.sha256(PDF + bytes([0])).hexdigest()).count() == 1


def test_only_author_or_owner_may_upload_or_remove(author1, author2, hr_emp, make_policy):
    version = make_policy()
    assert upload(_client(author2), version, "a.pdf", PDF).status_code == 403
    assert upload(_client(hr_emp), version, "a.pdf", PDF).status_code == 403
    services.add_attachment(author1, version, SimpleUploadedFile("a.pdf", PDF))
    attachment = version.attachments.get()
    assert _client(author2).post(f"/attachments/{attachment.pk}/remove/").status_code == 403
    assert _client(author1).post(f"/attachments/{attachment.pk}/remove/").status_code == 302
    assert not version.attachments.exists() and StoredFile.objects.count() == 1  # file kept
    assert _last("ATTACHMENT_REMOVED").changes["name"] == "a.pdf"


def test_submitted_version_rejects_upload_and_removal(author1, make_policy):
    version = make_policy()
    services.add_attachment(author1, version, SimpleUploadedFile("a.pdf", PDF))
    force_status(version, "PENDING_REVIEW")
    with pytest.raises(Exception) as exc:
        services.add_attachment(author1, version, SimpleUploadedFile("b.pdf", PDF + b"1"))
    assert exc.value.code == "INVALID_TRANSITION"
    with pytest.raises(BusinessRuleViolation):
        services.remove_attachment(author1, version.attachments.get())
    assert version.attachments.count() == 1


@pytest.mark.tc("TC-UA-18")
def test_download_is_scoped_and_hardened(author1, hr_emp, it_emp, approver1, make_policy):
    version = make_policy()
    attachment = services.add_attachment(author1, version, SimpleUploadedFile("Quy trình.pdf", PDF))
    url = f"/attachments/{attachment.pk}/download/"
    for outsider in (hr_emp, it_emp):
        assert _client(outsider).get(url).status_code == 404  # draft of someone else
        denied = _last("ACCESS_DENIED")
        assert denied.actor_id == outsider.pk and denied.resource_type == "attachment"
        assert denied.failure_reason == "OUT_OF_SCOPE"
    r = _client(author1).get(url)
    assert r.status_code == 200 and b"".join(r.streaming_content) == PDF
    assert r["Content-Type"] == "application/pdf" and r["X-Content-Type-Options"] == "nosniff"
    assert r["Content-Disposition"].startswith("attachment;") and "no-store" in r["Cache-Control"]
    assert _last("ATTACHMENT_DOWNLOADED").actor_id == author1.pk
    # once effective and in scope, the HR reader may download; the IT reader still may not
    force_effective(version, approver1)
    assert _client(hr_emp).get(url).status_code == 200
    assert _client(it_emp).get(url).status_code == 404
    assert Client().get(url).status_code == 302  # anonymous -> login


def test_tampered_file_is_refused_and_logged(author1, make_policy, private_media):
    version = make_policy()
    attachment = services.add_attachment(author1, version, SimpleUploadedFile("a.pdf", PDF))
    (private_media / attachment.file.storage_path).write_bytes(b"%PDF-tampered")
    r = _client(author1).get(f"/attachments/{attachment.pk}/download/")
    assert r.status_code == 409
    entry = _last("INTEGRITY_MISMATCH")
    assert entry.category == "INTEGRITY" and entry.failure_reason == "STORED_FILE_HASH_MISMATCH"
    (private_media / attachment.file.storage_path).unlink()
    assert _client(author1).get(f"/attachments/{attachment.pk}/download/").status_code == 409
