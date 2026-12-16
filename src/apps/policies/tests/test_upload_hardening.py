"""Phase 11 hardening: a corpus of malicious uploads must all be rejected (SECURITY_DESIGN §12.6)."""

import io
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.policies.uploads import MAX_ZIP_ENTRIES, UploadRejected, validate_upload

PDF = b"%PDF-1.7\n%%EOF\n"


def _zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


_MIN = {"[Content_Types].xml": b"<x/>", "word/document.xml": b"<w/>"}

_MANY = {f"f{i}.txt": b"" for i in range(MAX_ZIP_ENTRIES + 1)}

SAMPLES = [
    ("shell.php", b"<?php system($_GET['c']); ?>", "BAD_EXTENSION"),
    ("logo.svg", b"<svg onload='alert(1)'/>", "BAD_EXTENSION"),
    ("run.js", b"alert(1)", "BAD_EXTENSION"),
    ("setup.exe", b"MZ\x90\x00", "BAD_EXTENSION"),
    ("noext", PDF, "BAD_EXTENSION"),
    ("archive.zip", _zip(_MIN), "BAD_EXTENSION"),
    ("page.html.pdf.html", b"<html></html>", "BAD_EXTENSION"),
    ("elf.pdf", b"\x7fELF\x02\x01\x01", "BAD_SIGNATURE"),
    ("zip-as.pdf", b"PK\x03\x04" + b"\0" * 30, "BAD_SIGNATURE"),
    ("lead-junk.pdf", b"   " + PDF, "BAD_SIGNATURE"),
    ("abs.docx", _zip({**_MIN, "/etc/passwd": b"x"}), "ZIP_UNSAFE_PATH"),
    ("drive.docx", _zip({**_MIN, "C:evil.dll": b"x"}), "ZIP_UNSAFE_PATH"),
    ("backslash.docx", _zip({**_MIN, r"..\..\evil": b"x"}), "ZIP_UNSAFE_PATH"),
    ("macro-case.docx", _zip({**_MIN, "word/VBAProject.BIN": b"x"}), "MACRO_PRESENT"),
    ("many.docx", _zip({**_MIN, **_MANY}), "ZIP_TOO_MANY_ENTRIES"),
    ("rar-as.docx", b"Rar!\x1a\x07\x00", "NOT_DOCX"),
]


def test_corpus_has_at_least_ten_samples():
    assert len(SAMPLES) >= 10


@pytest.mark.parametrize("name,data,reason", SAMPLES, ids=[s[0] for s in SAMPLES])
def test_malicious_sample_rejected(name, data, reason):
    with pytest.raises(UploadRejected) as exc:
        validate_upload(SimpleUploadedFile(name, data))
    assert exc.value.reason_code == reason
