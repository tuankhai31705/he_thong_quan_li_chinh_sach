"""Request metadata used for audit logging (IP, user agent, request id)."""

from __future__ import annotations

import contextvars
import ipaddress
from dataclasses import dataclass

from django.conf import settings

current_request_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)

USER_AGENT_MAX = 200


def _valid_ip(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def get_client_ip(request) -> str | None:
    """Client IP. Behind Nginx (USE_X_FORWARDED_FOR) take the right-most X-Forwarded-For
    entry, which is the address Nginx itself saw; never trust client-supplied left entries."""
    if getattr(settings, "USE_X_FORWARDED_FOR", False):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            ip = _valid_ip(forwarded.split(",")[-1])
            if ip:
                return ip
    return _valid_ip(request.META.get("REMOTE_ADDR"))


@dataclass(frozen=True)
class RequestMeta:
    ip_address: str | None = None
    user_agent: str | None = None
    request_id: str | None = None

    @classmethod
    def from_request(cls, request) -> RequestMeta:
        ua = request.META.get("HTTP_USER_AGENT", "")[:USER_AGENT_MAX] or None
        return cls(
            ip_address=get_client_ip(request),
            user_agent=ua,
            request_id=getattr(request, "request_id", None) or current_request_id.get(),
        )

    @classmethod
    def system(cls) -> RequestMeta:
        return cls(request_id=current_request_id.get())
