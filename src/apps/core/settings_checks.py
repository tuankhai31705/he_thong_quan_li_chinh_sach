"""Production configuration guard (SECURITY_DESIGN §8)."""

from django.core.exceptions import ImproperlyConfigured

MIN_SECRET_LENGTH = 50


def validate_production_settings(
    *, debug: bool, allowed_hosts: list[str], secrets_by_name: dict[str, str], demo_enabled: bool = False
) -> None:
    """Raise ImproperlyConfigured if the configuration is unsafe for production."""
    if debug:
        raise ImproperlyConfigured("DEBUG must be false in production.")
    if demo_enabled:  # review finding R-03: seed_demo/seed_load create accounts and print their password
        raise ImproperlyConfigured("DEMO_DATA_ENABLED must be false in production.")
    if not allowed_hosts or "*" in allowed_hosts:
        raise ImproperlyConfigured("ALLOWED_HOSTS must list explicit host names in production.")
    for name, value in secrets_by_name.items():
        if not value or len(value) < MIN_SECRET_LENGTH or "change-me" in value:
            raise ImproperlyConfigured(
                f"{name} must be a random value of at least {MIN_SECRET_LENGTH} characters."
            )
    values = list(secrets_by_name.values())
    if len(set(values)) != len(values):
        raise ImproperlyConfigured("DJANGO_SECRET_KEY, AUDIT_HMAC_KEY and APPROVAL_HMAC_KEY must differ.")
