"""Datová vrstva (Repository) — veškeré SQL dotazy oddělené od business logiky.

Všechny SELECT/INSERT dotazy používají standardní SQL a `?` parametry, takže bez úprav
fungují na lokální SQLite i na produkční Azure SQL Database Free Offer.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Sequence

from .base import DatabaseAdapter


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")


class AnalyticsRepository:
    """Multi-project datový přístup nad DatabaseAdapterem."""

    def __init__(self, db: DatabaseAdapter) -> None:
        self.db = db

    # --- Projects ---

    def list_projects(self) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT id, name, domain, default_lang, gsc_site_url, ig_account_id, fb_page_id, created_at
            FROM projects
            ORDER BY CASE WHEN id = 'edouard-camians' THEN 0 ELSE 1 END, name ASC
            """
        )

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        return self.db.fetch_one(
            """
            SELECT id, name, domain, default_lang, gsc_site_url, ig_account_id, fb_page_id, created_at
            FROM projects
            WHERE id = ?
            """,
            (project_id,),
        )

    def upsert_project(
        self,
        *,
        project_id: str,
        name: str,
        domain: str,
        default_lang: str = "cs",
        gsc_site_url: str | None = None,
        ig_account_id: str | None = None,
        fb_page_id: str | None = None,
    ) -> None:
        self.db.upsert(
            table="projects",
            columns=[
                "id",
                "name",
                "domain",
                "default_lang",
                "gsc_site_url",
                "ig_account_id",
                "fb_page_id",
            ],
            conflict_columns=["id"],
            rows=[(project_id, name, domain, default_lang, gsc_site_url, ig_account_id, fb_page_id)],
        )

    # --- Web Events (100% cookieless, bez IP) ---

    def insert_web_event(
        self,
        *,
        project_id: str,
        path: str,
        occurred_at: str | None = None,
        referrer_host: str | None = None,
        utm_source: str | None = None,
        utm_medium: str | None = None,
        utm_campaign: str | None = None,
        device_type: str | None = None,
        country_code: str | None = None,
    ) -> int:
        ts = occurred_at or utc_now_iso()
        return self.db.execute(
            """
            INSERT INTO web_events (
                project_id, occurred_at, path, referrer_host,
                utm_source, utm_medium, utm_campaign, device_type, country_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                ts,
                path[:512],
                referrer_host[:255] if referrer_host else None,
                utm_source[:100] if utm_source else None,
                utm_medium[:100] if utm_medium else None,
                utm_campaign[:150] if utm_campaign else None,
                device_type[:32] if device_type else None,
                country_code[:8] if country_code else None,
            ),
        )

    def insert_web_events_bulk(self, rows: Sequence[Sequence[Any]]) -> int:
        return self.db.executemany(
            """
            INSERT INTO web_events (
                project_id, occurred_at, path, referrer_host,
                utm_source, utm_medium, utm_campaign, device_type, country_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    def get_web_events(self, project_id: str, since_utc: str) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT id, project_id, occurred_at, path, referrer_host,
                   utm_source, utm_medium, utm_campaign, device_type, country_code
            FROM web_events
            WHERE project_id = ? AND occurred_at >= ?
            ORDER BY occurred_at ASC
            """,
            (project_id, since_utc),
        )

    def get_web_events_between(
        self, project_id: str, start_utc: str, end_utc: str
    ) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT id, project_id, occurred_at, path, referrer_host,
                   utm_source, utm_medium, utm_campaign, device_type, country_code
            FROM web_events
            WHERE project_id = ? AND occurred_at >= ? AND occurred_at <= ?
            ORDER BY occurred_at ASC
            """,
            (project_id, start_utc, end_utc),
        )

    # --- SEO / Google Search Console ---

    def upsert_seo_gsc_daily(self, rows: Sequence[Sequence[Any]]) -> int:
        return self.db.upsert(
            table="seo_gsc_daily",
            columns=[
                "project_id",
                "metric_date",
                "query",
                "page_url",
                "clicks",
                "impressions",
                "ctr",
                "avg_position",
            ],
            conflict_columns=["project_id", "metric_date", "query", "page_url"],
            rows=rows,
        )

    def get_seo_rows(self, project_id: str, since_date: str) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT project_id, metric_date, query, page_url, clicks, impressions, ctr, avg_position
            FROM seo_gsc_daily
            WHERE project_id = ? AND metric_date >= ?
            ORDER BY metric_date ASC
            """,
            (project_id, since_date),
        )

    # --- Social Posts & Hourly Snapshots ---

    def upsert_social_posts(self, rows: Sequence[Sequence[Any]]) -> int:
        return self.db.upsert(
            table="social_posts",
            columns=[
                "id",
                "project_id",
                "platform",
                "published_at",
                "title_excerpt",
                "permalink",
                "media_type",
            ],
            conflict_columns=["id"],
            rows=rows,
        )

    def get_social_posts(
        self,
        project_id: str,
        since_utc: str | None = None,
        platform: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["project_id = ?"]
        params: list[Any] = [project_id]
        if since_utc:
            clauses.append("published_at >= ?")
            params.append(since_utc)
        if platform:
            clauses.append("platform = ?")
            params.append(platform)
        where_sql = " AND ".join(clauses)
        return self.db.fetch_all(
            f"""
            SELECT id, project_id, platform, published_at, title_excerpt, permalink, media_type
            FROM social_posts
            WHERE {where_sql}
            ORDER BY published_at DESC
            """,
            params,
        )

    def get_social_post(self, post_id: str) -> dict[str, Any] | None:
        return self.db.fetch_one(
            """
            SELECT id, project_id, platform, published_at, title_excerpt, permalink, media_type
            FROM social_posts
            WHERE id = ?
            """,
            (post_id,),
        )

    def insert_social_snapshots_bulk(self, rows: Sequence[Sequence[Any]]) -> int:
        return self.db.executemany(
            """
            INSERT INTO social_post_snapshots (
                post_id, captured_at, likes_count, comments_count,
                shares_count, saved_count, reach_count, views_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    def get_social_snapshots_for_project(
        self, project_id: str, since_utc: str
    ) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT s.id, s.post_id, s.captured_at, s.likes_count, s.comments_count,
                   s.shares_count, s.saved_count, s.reach_count, s.views_count,
                   p.platform, p.published_at, p.media_type, p.title_excerpt, p.permalink
            FROM social_post_snapshots s
            INNER JOIN social_posts p ON p.id = s.post_id
            WHERE p.project_id = ? AND s.captured_at >= ?
            ORDER BY s.post_id ASC, s.captured_at ASC
            """,
            (project_id, since_utc),
        )

    def get_snapshots_for_post(self, post_id: str) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT id, post_id, captured_at, likes_count, comments_count,
                   shares_count, saved_count, reach_count, views_count
            FROM social_post_snapshots
            WHERE post_id = ?
            ORDER BY captured_at ASC
            """,
            (post_id,),
        )

    # --- Social Account Daily ---

    def upsert_social_account_daily(self, rows: Sequence[Sequence[Any]]) -> int:
        return self.db.upsert(
            table="social_account_daily",
            columns=[
                "project_id",
                "platform",
                "metric_date",
                "followers_count",
                "media_count",
                "profile_views",
            ],
            conflict_columns=["project_id", "platform", "metric_date"],
            rows=rows,
        )

    def get_social_account_daily(
        self, project_id: str, since_date: str, platform: str | None = None
    ) -> list[dict[str, Any]]:
        if platform:
            return self.db.fetch_all(
                """
                SELECT project_id, platform, metric_date, followers_count, media_count, profile_views
                FROM social_account_daily
                WHERE project_id = ? AND platform = ? AND metric_date >= ?
                ORDER BY metric_date ASC
                """,
                (project_id, platform, since_date),
            )
        return self.db.fetch_all(
            """
            SELECT project_id, platform, metric_date, followers_count, media_count, profile_views
            FROM social_account_daily
            WHERE project_id = ? AND metric_date >= ?
            ORDER BY metric_date ASC
            """,
            (project_id, since_date),
        )

    # --- Pomocné čištění pro deterministický re-seed ---

    def clear_project_data(self, project_id: str) -> None:
        """Smaže analytická data projektu (používá se pouze při `seed --reset`)."""
        self.db.execute(
            """
            DELETE FROM social_post_snapshots
            WHERE post_id IN (SELECT id FROM social_posts WHERE project_id = ?)
            """,
            (project_id,),
        )
        self.db.execute("DELETE FROM social_posts WHERE project_id = ?", (project_id,))
        self.db.execute("DELETE FROM social_account_daily WHERE project_id = ?", (project_id,))
        self.db.execute("DELETE FROM seo_gsc_daily WHERE project_id = ?", (project_id,))
        self.db.execute("DELETE FROM web_events WHERE project_id = ?", (project_id,))

    def get_latest_activity_timestamp(self, project_id: str) -> datetime:
        """Vrátí nejnovější časové razítko dat projektu (nebo aktuální UTC)."""
        row = self.db.fetch_one(
            """
            SELECT MAX(occurred_at) AS latest_ts FROM web_events WHERE project_id = ?
            """,
            (project_id,),
        )
        if row and row.get("latest_ts"):
            raw = str(row["latest_ts"]).replace("T", " ").replace("Z", "")
            try:
                return datetime.fromisoformat(raw).replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        return datetime.now(timezone.utc)

    def cutoff_iso(self, days: int, reference: datetime | None = None) -> tuple[str, str]:
        ref = (reference or datetime.now(timezone.utc)).astimezone(timezone.utc)
        # Zarovnání na půlnoc (00:00:00 UTC) zaručí kompletní denní sloupce a stabilní počty při nových událostech
        start_of_day = ref.replace(hour=0, minute=0, second=0, microsecond=0)
        since_dt = start_of_day - timedelta(days=max(days - 1, 0))
        return (
            since_dt.strftime("%Y-%m-%d %H:%M:%S"),
            since_dt.strftime("%Y-%m-%d"),
        )
