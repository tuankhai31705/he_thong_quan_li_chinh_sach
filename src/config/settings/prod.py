"""Production settings. Startup fails on insecure configuration (SECURITY_DESIGN §8)."""

from apps.core.settings_checks import validate_production_settings

from .base import *  # noqa: F403
from .base import APPROVAL_HMAC_KEY, AUDIT_HMAC_KEY, DEMO_DATA_ENABLED, SECRET_KEY, env

DEBUG = env.bool("DEBUG", default=False)

SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
# ADR-021: HSTS preload is an organisational commitment for a real domain; only this one
# deployment-check warning is silenced while preload stays off.
SILENCED_SYSTEM_CHECKS = [] if SECURE_HSTS_PRELOAD else ["security.W021"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"},
}


validate_production_settings(
    debug=DEBUG,
    demo_enabled=DEMO_DATA_ENABLED,
    allowed_hosts=ALLOWED_HOSTS,
    secrets_by_name={
        "DJANGO_SECRET_KEY": SECRET_KEY,
        "AUDIT_HMAC_KEY": AUDIT_HMAC_KEY,
        "APPROVAL_HMAC_KEY": APPROVAL_HMAC_KEY,
    },
)
