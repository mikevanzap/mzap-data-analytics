"""Volitelný Facebook Page Graph API konektor (hodinové snapshoty příspěvků a sledujících)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from ..db.repository import AnalyticsRepository
from .http_client import JsonHttpClient
from .instagram import _parse_ig_timestamp


@dataclass
class FacebookCollectResult:
    project_id: str
    posts_synced: int
    snapshots_written: int


class FacebookPageCollector:
    """Volitelný sběrač statistik pro Facebook Page (Meta Graph API)."""

    def __init__(
        self,
        *,
        page_access_token: str,
        api_version: str = "v22.0",
        snapshot_window_days: int = 7,
        http: JsonHttpClient | None = None,
    ) -> None:
        self.page_access_token = page_access_token
        self.api_version = api_version
        self.snapshot_window_days = snapshot_window_days
        self.http = http or JsonHttpClient()
        self.graph_base = f"https://graph.facebook.com/{self.api_version}"

    def collect_project(
        self,
        repo: AnalyticsRepository,
        *,
        project_id: str,
        fb_page_id: str,
        now: datetime | None = None,
    ) -> FacebookCollectResult:
        if not self.page_access_token or not fb_page_id:
            raise ValueError("Pro FacebookPageCollector jsou vyžadovány page_access_token a fb_page_id.")

        capture_dt = now or datetime.now(timezone.utc)
        captured_iso = capture_dt.replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
        today_str = capture_dt.strftime("%Y-%m-%d")

        page_info = self.http.get_json(
            f"{self.graph_base}/{fb_page_id}",
            params={
                "fields": "id,name,followers_count,fan_count",
                "access_token": self.page_access_token,
            },
        )
        followers = int(page_info.get("followers_count", page_info.get("fan_count", 0)))

        posts_resp = self.http.get_json(
            f"{self.graph_base}/{fb_page_id}/posts",
            params={
                "fields": "id,message,created_time,permalink_url,shares,reactions.summary(true),comments.summary(true)",
                "limit": 30,
                "access_token": self.page_access_token,
            },
        )
        items: list[dict[str, Any]] = posts_resp.get("data", [])

        repo.upsert_social_account_daily(
            [(project_id, "facebook", today_str, followers, len(items), 0)]
        )

        post_rows: list[tuple[Any, ...]] = []
        snapshot_rows: list[tuple[Any, ...]] = []
        cutoff_dt = capture_dt - timedelta(days=self.snapshot_window_days)

        for item in items:
            post_id = str(item["id"])
            published_dt = _parse_ig_timestamp(str(item.get("created_time", captured_iso)))
            published_iso = published_dt.strftime("%Y-%m-%d %H:%M:%S")
            message = (item.get("message") or "").strip().replace("\n", " ")[:300]

            post_rows.append(
                (
                    post_id,
                    project_id,
                    "facebook",
                    published_iso,
                    message,
                    item.get("permalink_url"),
                    "POST",
                )
            )

            if published_dt >= cutoff_dt:
                likes = int(((item.get("reactions") or {}).get("summary") or {}).get("total_count", 0))
                comments = int(((item.get("comments") or {}).get("summary") or {}).get("total_count", 0))
                shares = int((item.get("shares") or {}).get("count", 0))
                snapshot_rows.append(
                    (post_id, captured_iso, likes, comments, shares, 0, 0, 0)
                )

        if post_rows:
            repo.upsert_social_posts(post_rows)
        if snapshot_rows:
            repo.insert_social_snapshots_bulk(snapshot_rows)

        return FacebookCollectResult(
            project_id=project_id,
            posts_synced=len(post_rows),
            snapshots_written=len(snapshot_rows),
        )
