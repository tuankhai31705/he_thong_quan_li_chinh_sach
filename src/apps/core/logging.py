import json
import logging
from datetime import UTC, datetime

from .request_meta import current_request_id


class RequestIDFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        request = getattr(record, "request", None)  # django.request logs run after middleware returns
        record.request_id = current_request_id.get() or getattr(request, "request_id", None)
        return True


class JSONFormatter(logging.Formatter):
    """One JSON object per line. Never log request bodies or credentials."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)
