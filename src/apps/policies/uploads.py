"""Safe attachment handling (SECURITY_DESIGN §5, FR-02.05, TH-21/22/27).

Validation order: size -> extension -> signature/structure -> (optional) scanner.
Files are stored outside the web root under a server-generated name; the client file
name is only normalised for display.
"""

import hashlib
import uuid
import zipfile
from dataclasses import dataclass

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils.text import get_valid_filename

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ALLOWED = {".pdf": PDF, ".docx": DOCX}
MAX_ZIP_ENTRIES = 1000
MAX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_RATIO = 100
MAX_FILES_PER_VERSION = 5
CHUNK = 64 * 1024


class UploadRejected(Exception):
    def __init__(self, reason_code: str, message: str):
        super().__init__(message)
        self.reason_code = reason_code
        self.message = message


@dataclass
class ValidatedUpload:
    display_name: str
    content_type: str
    size: int
    sha256: str
    data: bytes


class FileScanner:
    """Extension point (default no-op). Replace via settings.FILE_SCANNER to plug ClamAV (clamd)."""

    def scan(self, data: bytes, name: str) -> None:  # pragma: no cover - default does nothing
        return None


def display_name(raw: str) -> str:
    base = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = get_valid_filename(base)[:200]
    return cleaned or "tep-dinh-kem"


def _check_pdf(data: bytes) -> None:
    if not data.startswith(b"%PDF-"):
        raise UploadRejected("BAD_SIGNATURE", "Nội dung tệp không phải PDF.")


def _check_docx(path_or_file) -> None:
    try:
        with zipfile.ZipFile(path_or_file) as z:
            infos = z.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise UploadRejected("ZIP_TOO_MANY_ENTRIES", "Tệp DOCX có quá nhiều mục.")
            names = [i.filename for i in infos]
            total = 0
            for info in infos:
                name = info.filename
                if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/") or ":" in name:
                    raise UploadRejected("ZIP_UNSAFE_PATH", "Tệp DOCX chứa đường dẫn không an toàn.")
                total += info.file_size
                if info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
                    raise UploadRejected("ZIP_BOMB", "Tệp DOCX có tỷ lệ nén bất thường.")
            if total > MAX_UNCOMPRESSED:
                raise UploadRejected("ZIP_BOMB", "Tệp DOCX giải nén quá lớn.")
            lowered = [n.lower() for n in names]
            if "[content_types].xml" not in lowered or "word/document.xml" not in lowered:
                raise UploadRejected("NOT_DOCX", "Tệp không phải tài liệu DOCX hợp lệ.")
            if any(n.endswith("vbaproject.bin") for n in lowered):
                raise UploadRejected("MACRO_PRESENT", "Không chấp nhận tệp DOCX chứa macro.")
    except zipfile.BadZipFile as exc:
        raise UploadRejected("NOT_DOCX", "Tệp không phải tài liệu DOCX hợp lệ.") from exc


def validate_upload(uploaded) -> ValidatedUpload:
    name = display_name(getattr(uploaded, "name", ""))
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    if ext not in ALLOWED:
        raise UploadRejected("BAD_EXTENSION", "Chỉ chấp nhận tệp PDF hoặc DOCX.")
    limit = settings.MAX_ATTACHMENT_SIZE
    if uploaded.size is not None and uploaded.size > limit:
        raise UploadRejected("TOO_LARGE", "Tệp vượt quá 10 MB.")
    digest = hashlib.sha256()
    buffer = bytearray()
    for chunk in uploaded.chunks(CHUNK):
        buffer.extend(chunk)
        if len(buffer) > limit:
            raise UploadRejected("TOO_LARGE", "Tệp vượt quá 10 MB.")
        digest.update(chunk)
    data = bytes(buffer)
    if not data:
        raise UploadRejected("EMPTY", "Tệp rỗng.")
    if ext == ".pdf":
        _check_pdf(data)
    else:
        import io

        _check_docx(io.BytesIO(data))
    FileScanner().scan(data, name)
    return ValidatedUpload(name, ALLOWED[ext], len(data), digest.hexdigest(), data)


def store_bytes(data: bytes) -> str:
    """Write under a server-generated path; returns the storage path."""
    ident = uuid.uuid4().hex
    path = f"{ident[:2]}/{ident[2:4]}/{ident}.bin"
    return default_storage.save(path, ContentFile(data))
