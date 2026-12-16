"""Canonical serialisation, SHA-256 and HMAC helpers (SECURITY_DESIGN §6, §7).

Only standard library primitives are used; nothing here is custom cryptography.
"""

import hashlib
import hmac
import json
import unicodedata
from typing import Any

ZERO_HASH = "0" * 64


def normalize_text(value: str) -> str:
    """NFC, LF line endings, no trailing whitespace at the end of the text."""
    value = unicodedata.normalize("NFC", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    return value.rstrip()


def _normalize(obj: Any) -> Any:
    if isinstance(obj, str):
        return unicodedata.normalize("NFC", obj)
    if isinstance(obj, dict):
        return {unicodedata.normalize("NFC", str(k)): _normalize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_normalize(v) for v in obj]
    if obj is None or isinstance(obj, (bool, int)):
        return obj
    if isinstance(obj, float):
        raise TypeError("Floats are not allowed in canonical data")
    raise TypeError(f"Unsupported type in canonical data: {type(obj).__name__}")


def canonical_json(obj: Any) -> bytes:
    """Deterministic UTF-8 JSON: NFC strings, sorted keys, no whitespace."""
    return json.dumps(_normalize(obj), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hmac_sha256_hex(key: str, message: str) -> str:
    return hmac.new(key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
