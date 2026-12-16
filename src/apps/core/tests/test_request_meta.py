from django.test import RequestFactory

from apps.core.request_meta import RequestMeta, get_client_ip

rf = RequestFactory()


def test_ip_from_remote_addr_when_proxy_not_trusted(settings):
    settings.USE_X_FORWARDED_FOR = False
    req = rf.get("/", REMOTE_ADDR="10.1.1.1", HTTP_X_FORWARDED_FOR="1.2.3.4")
    assert get_client_ip(req) == "10.1.1.1"


def test_ip_uses_rightmost_forwarded_entry_behind_proxy(settings):
    settings.USE_X_FORWARDED_FOR = True
    req = rf.get("/", REMOTE_ADDR="172.18.0.5", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9")
    assert get_client_ip(req) == "203.0.113.9"


def test_invalid_ip_values_are_ignored(settings):
    settings.USE_X_FORWARDED_FOR = True
    req = rf.get("/", REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR="not-an-ip")
    assert get_client_ip(req) == "10.0.0.2"


def test_user_agent_truncated():
    req = rf.get("/", HTTP_USER_AGENT="x" * 500, REMOTE_ADDR="10.0.0.3")
    assert len(RequestMeta.from_request(req).user_agent) == 200
