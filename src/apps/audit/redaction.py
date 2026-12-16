"""Remove sensitive values before they reach the audit log (BR-07.04)."""

from typing import Any

SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "session",
    "csrf",
    "authorization",
    "cookie",
    "key",
    "signature",
)
REDACTED = "[REDACTED]"
MAX_STRING = 1000


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(part in lowered for part in SENSITIVE_KEY_PARTS)


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): (REDACTED if is_sensitive_key(str(k)) else redact(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return value if len(value) <= MAX_STRING else value[:MAX_STRING] + "…"
    if value is None or isinstance(value, (bool, int)):
        return value
    return str(value)  # dates, decimals, UUIDs, floats -> stable text
