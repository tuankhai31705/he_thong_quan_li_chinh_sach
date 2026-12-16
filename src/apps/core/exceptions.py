"""Business-rule errors raised by services and turned into user messages by views."""


class ErrorCode:
    PERMISSION_DENIED = "PERMISSION_DENIED"
    SOD_VIOLATION = "SOD_VIOLATION"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    CONFLICT = "CONFLICT"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    INTEGRITY_MISMATCH = "INTEGRITY_MISMATCH"
    STALE_LOCK = "STALE_LOCK"
    ALREADY_PROCESSED = "ALREADY_PROCESSED"
    IN_PROGRESS_EXISTS = "IN_PROGRESS_EXISTS"


class BusinessRuleViolation(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"
