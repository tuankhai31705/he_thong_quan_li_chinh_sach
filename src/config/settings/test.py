"""Test settings.

Secrets are generated per test run (never reused, never committed).
DATABASE_URL may point to PostgreSQL (CI); otherwise an SQLite file is used.
"""

import os
import secrets

for _key in ("DJANGO_SECRET_KEY", "AUDIT_HMAC_KEY", "APPROVAL_HMAC_KEY"):
    os.environ.setdefault(_key, secrets.token_urlsafe(64))
os.environ.setdefault("DATABASE_URL", "sqlite:///var/test.sqlite3")

from .base import *  # noqa: E402, F403
from .base import BASE_DIR  # noqa: E402

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = [
    # Argon2 stays first so hashing behaviour is the real one; tests that create
    # many users should use factories with set_unusable_password where possible.
    "django.contrib.auth.hashers.Argon2PasswordHasher",
]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PRIVATE_MEDIA_ROOT = BASE_DIR / "var" / "test_private_media"
AUDIT_CHECKPOINT_DIR = BASE_DIR / "var" / "test_audit_checkpoints"
LOGGING = {"version": 1, "disable_existing_loggers": False}
