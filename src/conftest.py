"""Shared pytest configuration.

`postgres_only` tests are skipped on SQLite and must be reported as Not Run
for that environment (ADR-020, TEST_PLAN §7) - never as Pass.
"""

import pytest
from django.db import connection


def pytest_collection_modifyitems(config, items):
    if connection.vendor == "postgresql":
        return
    skip = pytest.mark.skip(reason="postgres_only: Not Run on SQLite (ADR-020)")
    for item in items:
        if "postgres_only" in item.keywords:
            item.add_marker(skip)
