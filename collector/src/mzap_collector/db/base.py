"""Rozhraní databázového adaptéru pro přenositelnost mezi SQLite a Azure SQL."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Sequence


class DatabaseAdapter(ABC):
    """Společné rozhraní pro SQLite (lokální vývoj) i Azure SQL Free (produkce)."""

    dialect: str = "generic"

    @abstractmethod
    def init_schema(self) -> None:
        """Idempotentně inicializuje databázové tabulky a výchozí projekt."""

    @abstractmethod
    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        """Provede SELECT a vrátí seznam slovníků."""

    @abstractmethod
    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        """Provede SELECT a vrátí jeden záznam nebo None."""

    @abstractmethod
    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Provede INSERT/UPDATE/DELETE a vrátí počet ovlivněných řádků."""

    @abstractmethod
    def executemany(self, sql: str, seq_of_params: Sequence[Sequence[Any]]) -> int:
        """Hromadné provedení příkazu v jedné transakci."""

    @abstractmethod
    def upsert(
        self,
        table: str,
        columns: Sequence[str],
        conflict_columns: Sequence[str],
        rows: Sequence[Sequence[Any]],
    ) -> int:
        """Dialektově korektní UPSERT (SQLite ON CONFLICT vs. Azure SQL MERGE)."""

    @abstractmethod
    def close(self) -> None:
        """Uzavře databázové připojení."""

    def __enter__(self) -> "DatabaseAdapter":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()
