import json
import logging

from django.test import RequestFactory

from apps.core.logging import JSONFormatter, RequestIDFilter


def _record(**extra):
    record = logging.LogRecord("t", logging.WARNING, __file__, 1, "Not Found: %s", ("/x",), None)
    for k, v in extra.items():
        setattr(record, k, v)
    return record


def test_request_id_taken_from_request_when_context_is_gone():
    request = RequestFactory().get("/x")
    request.request_id = "11111111-1111-1111-1111-111111111111"
    record = _record(request=request)
    RequestIDFilter().filter(record)
    payload = json.loads(JSONFormatter().format(record))
    assert payload["request_id"] == request.request_id
    assert payload["msg"] == "Not Found: /x" and payload["level"] == "WARNING"
