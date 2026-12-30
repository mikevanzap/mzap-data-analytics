"""Produkční adaptér pro Azure SQL Database Free Offer (T-SQL přes pyodbc)."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable, Sequence, TypeVar

from .base import DatabaseAdapter

logger = logging.getLogger(__name__)
T = TypeVar("T")


class AzureSqlAdapter(DatabaseAdapter):
    """Azure SQL (Serverless Free Offer) implementace DatabaseAdapteru pomocí pyodbc.

    Obsahuje thread-safe zámek a automatický reconnect/retry pro případ probouzení
    Azure SQL Serverless databáze z Auto-Pause režimu.
    """

    dialect = "azure_sql"

    def __init__(self, connection_string: str, schema_path: Path | str) -> None:
        try:
            import pyodbc  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Pro připojení k Azure SQL nainstaluj pyodbc: `pip install pyodbc` "
                "(součást collector/requirements.txt a Docker image)."
            ) from exc

        self.schema_path = Path(schema_path)
        self._connection_string = connection_string
        self._pyodbc = pyodbc
        self._lock = threading.Lock()
        self._conn = self._connect()

    def _connect(self) -> Any:
        return self._pyodbc.connect(self._connection_string, autocommit=False)

    def _reconnect(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
        self._conn = self._connect()

    def _run_with_retry(self, fn: Callable[[], T], max_attempts: int = 3) -> T:
        with self._lock:
            last_exc: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn()
                except self._pyodbc.Error as exc:
                    last_exc = exc
                    if attempt >= max_attempts:
                        raise
                    wait_s = attempt * 2.0
                    logger.warning(
                        "Azure SQL dočasná chyba (pokus %d/%d, např. probouzení Serverless Auto-Pause): %s",
                        attempt,
                        max_attempts,
                        exc,
                    )
                    time.sleep(wait_s)
                    self._reconnect()
            assert last_exc is not None
            raise last_exc

    def init_schema(self) -> None:
        ddl = self.schema_path.read_text(encoding="utf-8")

        def _op() -> None:
            cur = self._conn.cursor()
            try:
                cur.execute(ddl)
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cur.close()

        self._run_with_retry(_op)

    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        def _op() -> list[dict[str, Any]]:
            cur = self._conn.cursor()
            try:
                cur.execute(sql, tuple(params))
                columns = [desc[0] for desc in cur.description or ()]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
            finally:
                cur.close()

        return self._run_with_retry(_op)

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        def _op() -> dict[str, Any] | None:
            cur = self._conn.cursor()
            try:
                cur.execute(sql, tuple(params))
                row = cur.fetchone()
                if row is None:
                    return None
                columns = [desc[0] for desc in cur.description or ()]
                return dict(zip(columns, row))
            finally:
                cur.close()

        return self._run_with_retry(_op)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        def _op() -> int:
            cur = self._conn.cursor()
            try:
                cur.execute(sql, tuple(params))
                self._conn.commit()
                return cur.rowcount
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cur.close()

        return self._run_with_retry(_op)

    def executemany(self, sql: str, seq_of_params: Sequence[Sequence[Any]]) -> int:
        if not seq_of_params:
            return 0

        def _op() -> int:
            cur = self._conn.cursor()
            try:
                cur.fast_executemany = True
                cur.executemany(sql, [tuple(p) for p in seq_of_params])
                self._conn.commit()
                return len(seq_of_params)
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cur.close()

        return self._run_with_retry(_op)

    def upsert(
        self,
        table: str,
        columns: Sequence[str],
        conflict_columns: Sequence[str],
        rows: Sequence[Sequence[Any]],
    ) -> int:
        """T-SQL MERGE pro idempotentní upsert v Azure SQL Database."""
        if not rows:
            return 0
        placeholders = ", ".join("?" for _ in columns)
        col_list = ", ".join(columns)
        src_cols = ", ".join(f"src.{c}" for c in columns)
        on_clause = " AND ".join(f"target.{c} = src.{c}" for c in conflict_columns)
        update_cols = [c for c in columns if c not in conflict_columns]

        when_matched = ""
        if update_cols:
            set_clause = ", ".join(f"target.{c} = src.{c}" for c in update_cols)
            when_matched = f"WHEN MATCHED THEN UPDATE SET {set_clause} "

        sql = (
            f"MERGE INTO dbo.{table} AS target "
            f"USING (VALUES ({placeholders})) AS src ({col_list}) "
            f"ON ({on_clause}) "
            f"{when_matched}"
            f"WHEN NOT MATCHED THEN INSERT ({col_list}) VALUES ({src_cols});"
        )
        return self.executemany(sql, rows)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
