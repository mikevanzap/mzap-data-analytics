"""Konfigurace prostředí pro MZAPDataAnalytics (načítání z env a volitelného .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def find_repo_root() -> Path:
    """Najde kořen repozitáře (obsahující složku docs/)."""
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "docs" / "schema.sql").exists():
            return parent
    return Path.cwd()


def load_dotenv_file(dotenv_path: Path) -> None:
    """Jednoduché načtení .env souboru bez externích závislostí (nepřepisuje existující env)."""
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    db_backend: str
    sqlite_db_path: Path
    azure_sql_connection_string: str
    api_host: str
    api_port: int
    api_cors_origin: str
    dashboard_api_token: str
    ig_access_token: str
    ig_token_expires_at: str
    ig_app_id: str
    ig_app_secret: str
    ig_account_id: str
    ig_snapshot_window_days: int
    ig_api_version: str
    fb_page_id: str
    fb_page_access_token: str
    gsc_service_account_file: str
    gsc_service_account_json: str
    gsc_access_token: str
    gsc_lookback_days: int
    alert_webhook_url: str
    token_refresh_threshold_days: int

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "Settings":
        repo_root = find_repo_root()
        load_dotenv_file(env_file or (repo_root / ".env"))

        raw_sqlite = os.environ.get("SQLITE_DB_PATH", "data/local/analytics.db")
        sqlite_path = Path(raw_sqlite)
        if not sqlite_path.is_absolute():
            sqlite_path = repo_root / sqlite_path

        return cls(
            repo_root=repo_root,
            db_backend=os.environ.get("DB_BACKEND", "sqlite").strip().lower(),
            sqlite_db_path=sqlite_path,
            azure_sql_connection_string=os.environ.get("AZURE_SQL_CONNECTION_STRING", "").strip(),
            api_host=os.environ.get("API_HOST", "127.0.0.1").strip(),
            api_port=int(os.environ.get("API_PORT") or os.environ.get("PORT") or "8787"),
            api_cors_origin=os.environ.get("API_CORS_ORIGIN", "*").strip(),
            dashboard_api_token=os.environ.get("DASHBOARD_API_TOKEN", "").strip(),
            ig_access_token=os.environ.get("IG_ACCESS_TOKEN", "").strip(),
            ig_token_expires_at=os.environ.get("IG_TOKEN_EXPIRES_AT", "").strip(),
            ig_app_id=os.environ.get("IG_APP_ID", "").strip(),
            ig_app_secret=os.environ.get("IG_APP_SECRET", "").strip(),
            ig_account_id=os.environ.get("IG_ACCOUNT_ID", "").strip(),
            ig_snapshot_window_days=int(os.environ.get("IG_SNAPSHOT_WINDOW_DAYS", "7")),
            ig_api_version=os.environ.get("IG_API_VERSION", "v22.0").strip(),
            fb_page_id=os.environ.get("FB_PAGE_ID", "").strip(),
            fb_page_access_token=os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip(),
            gsc_service_account_file=os.environ.get("GSC_SERVICE_ACCOUNT_FILE", "").strip(),
            gsc_service_account_json=os.environ.get("GSC_SERVICE_ACCOUNT_JSON", "").strip(),
            gsc_access_token=os.environ.get("GSC_ACCESS_TOKEN", "").strip(),
            gsc_lookback_days=int(os.environ.get("GSC_LOOKBACK_DAYS", "7")),
            alert_webhook_url=os.environ.get("ALERT_WEBHOOK_URL", "").strip(),
            token_refresh_threshold_days=int(os.environ.get("TOKEN_REFRESH_THRESHOLD_DAYS", "10")),
        )
