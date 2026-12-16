from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "apps.core"
    verbose_name = "Lõi hệ thống"

    def ready(self) -> None:
        from django.db.backends.signals import connection_created

        connection_created.connect(_configure_sqlite)


def _configure_sqlite(sender, connection, **kwargs) -> None:
    """Enable WAL + foreign keys on SQLite connections (dev only, ADR-020)."""
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
