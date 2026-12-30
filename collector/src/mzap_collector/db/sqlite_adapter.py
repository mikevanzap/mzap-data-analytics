"""Lokální SQLite databázový adaptér pro vývoj a testy bez nutnosti cloudu."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Sequence

from .base import DatabaseAdapter


class SqliteAdapter(DatabaseAdapter):
    """SQLite implementace DatabaseAdapteru s podporou cizích klíčů a idempotentního schématu."""

    dialect = "sqlite"

    def __init__(self, db_path: Path | str, schema_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._conn.execute("PRAGMA journal_mode = WAL;")

    def init_schema(self) -> None:
        ddl = self.schema_path.read_text(encoding="utf-8")
        # Zajistí idempotenci výchozího INSERT záznamu z docs/schema.sql při opakovaném spuštění
        ddl = ddl.replace("INSERT INTO projects", "INSERT OR IGNORE INTO projects")
        with self._conn:
            self._conn.executescript(ddl)
            # Přidáme analytické indexy pro rychlé dotazy na lokální SQLite
            self._conn.executescript(
                """
                CREATE INDEX IF NOT EXISTS idx_web_events_project_time
                    ON web_events (project_id, occurred_at);
                CREATE INDEX IF NOT EXISTS idx_seo_gsc_project_date
                    ON seo_gsc_daily (project_id, metric_date);
                CREATE INDEX IF NOT EXISTS idx_social_posts_project_pub
                    ON social_posts (project_id, published_at);
                CREATE INDEX IF NOT EXISTS idx_social_snapshots_post_time
                    ON social_post_snapshots (post_id, captured_at);
                """
            )

    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        cur = self._conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        cur = self._conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        with self._conn:
            cur = self._conn.execute(sql, params)
            return cur.rowcount

    def executemany(self, sql: str, seq_of_params: Sequence[Sequence[Any]]) -> int:
        if not seq_of_params:
            return 0
        with self._conn:
            cur = self._conn.executemany(sql, seq_of_params)
            return cur.rowcount

    def upsert(
        self,
        table: str,
        columns: Sequence[str],
        conflict_columns: Sequence[str],
        rows: Sequence[Sequence[Any]],
    ) -> int:
        if not rows:
            return 0
        col_list = ", ".join(columns)
        placeholders = ", ".join("?" for _ in columns)
        conflict_list = ", ".join(conflict_columns)
        update_cols = [c for c in columns if c not in conflict_columns]
        if update_cols:
            updates = ", ".join(f"{c} = excluded.{c}" for c in update_cols)
            sql = (
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders}) "
                f"ON CONFLICT ({conflict_list}) DO UPDATE SET {updates}"
            )
        else:
            sql = (
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders}) "
                f"ON CONFLICT ({conflict_list}) DO NOTHING"
            )
        return self.executemany(sql, rows)

    def close(self) -> None:
        self._conn.close()
