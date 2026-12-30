"""Databázová abstrakce: SQLite lokálně <-> Azure SQL Database Free Offer v produkci."""

from __future__ import annotations

from ..config import Settings
from .azure_sql_adapter import AzureSqlAdapter
from .base import DatabaseAdapter
from .sqlite_adapter import SqliteAdapter


def create_adapter(settings: Settings) -> DatabaseAdapter:
    """Factory pro výběr databázového adaptéru podle DB_BACKEND."""
    backend = settings.db_backend.lower()
    if backend == "sqlite":
        return SqliteAdapter(
            db_path=settings.sqlite_db_path,
            schema_path=settings.repo_root / "docs" / "schema.sql",
        )
    if backend in ("azure_sql", "azuresql", "mssql"):
        if not settings.azure_sql_connection_string:
            raise ValueError(
                "DB_BACKEND=azure_sql vyžaduje vyplněnou proměnnou AZURE_SQL_CONNECTION_STRING."
            )
        return AzureSqlAdapter(
            connection_string=settings.azure_sql_connection_string,
            schema_path=settings.repo_root / "docs" / "schema.azure.sql",
        )
    raise ValueError(f"Nepodporovaný DB_BACKEND: {settings.db_backend!r} (očekáváno 'sqlite' nebo 'azure_sql').")


__all__ = ["DatabaseAdapter", "SqliteAdapter", "AzureSqlAdapter", "create_adapter"]
