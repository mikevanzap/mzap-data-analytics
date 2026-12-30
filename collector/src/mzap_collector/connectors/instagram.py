"""Instagram Graph API konektor (Professional Creator/Business účet).

Důležité technické zásady (viz AGENTS.md):
- Používá výhradně aktuální metriky: `views`, `reach`, `saved`, `shares`,
  `total_interactions`, `like_count`, `comments_count`.
- NEPOUŽÍVÁ zrušené legacy metriky `impressions` ani `plays`.
- Hodinové snapshotování probíhá u čerstvých příspěvků do `snapshot_window_days` (výchozí 7 dní).
- Obsahuje kontrolu a automatickou obnovu long-lived tokenu před vypršením (~60 dní).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from ..db.repository import AnalyticsRepository, utc_now_iso
from .http_client import HttpApiError, JsonHttpClient, send_alert_webhook

logger = logging.getLogger(__name__)

# Povolené aktuální metriky Instagram Graph API (bez zrušených impressions / plays)
CURRENT_MEDIA_INSIGHT_METRICS: tuple[str, ...] = (
    "views",
    "reach",
    "saved",
    "shares",
    "total_interactions",
)


@dataclass
class TokenRefreshResult:
    refreshed: bool
    access_token: str | None
    expires_in_seconds: int | None
    message: str


@dataclass
class InstagramCollectResult:
    project_id: str
    posts_synced: int
    snapshots_written: int
    account_daily_written: int


class InstagramCollector:
    """Sběrač metrik a hodinových snapshotů z Instagram Graph API."""

    def __init__(
        self,
        *,
        access_token: str,
        api_version: str = "v22.0",
        snapshot_window_days: int = 7,
        app_id: str = "",
        app_secret: str = "",
        alert_webhook_url: str = "",
        http: JsonHttpClient | None = None,
    ) -> None:
        self.access_token = access_token
        self.api_version = api_version
        self.snapshot_window_days = snapshot_window_days
        self.app_id = app_id
        self.app_secret = app_secret
        self.alert_webhook_url = alert_webhook_url
        self.http = http or JsonHttpClient()
        self.graph_base = f"https://graph.facebook.com/{self.api_version}"
        self.ig_login_base = "https://graph.instagram.com"

    def check_and_refresh_token(
        self,
        *,
        expires_at_iso: str,
        threshold_days: int = 10,
        use_instagram_login: bool = False,
        now: datetime | None = None,
    ) -> TokenRefreshResult:
        """Obnoví long-lived token před expirací (Meta Graph API i Instagram Login)."""
        if not self.access_token:
            return TokenRefreshResult(False, None, None, "IG_ACCESS_TOKEN není nastaven.")

        current_utc = now or datetime.now(timezone.utc)
        needs_refresh = True
        if expires_at_iso:
            try:
                exp = datetime.fromisoformat(expires_at_iso.replace("Z", "+00:00"))
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                remaining = exp - current_utc
                if remaining > timedelta(days=threshold_days):
                    return TokenRefreshResult(
                        False,
                        self.access_token,
                        int(remaining.total_seconds()),
                        f"Token je platný ještě {remaining.days} dní — obnova zatím není nutná.",
                    )
            except ValueError:
                logger.warning("Neplatný formát IG_TOKEN_EXPIRES_AT=%r, pokusím se o obnovu.", expires_at_iso)

        if not needs_refresh:
            return TokenRefreshResult(False, self.access_token, None, "Obnova přeskočena.")

        try:
            if use_instagram_login:
                payload = self.http.get_json(
                    f"{self.ig_login_base}/refresh_access_token",
                    params={
                        "grant_type": "ig_refresh_token",
                        "access_token": self.access_token,
                    },
                )
            else:
                if not self.app_id or not self.app_secret:
                    msg = "Pro obnovu Meta Graph tokenu je potřeba IG_APP_ID a IG_APP_SECRET."
                    send_alert_webhook(self.alert_webhook_url, "IG Token Refresh Warning", msg, self.http)
                    return TokenRefreshResult(False, None, None, msg)
                payload = self.http.get_json(
                    f"{self.graph_base}/oauth/access_token",
                    params={
                        "grant_type": "fb_exchange_token",
                        "client_id": self.app_id,
                        "client_secret": self.app_secret,
                        "fb_exchange_token": self.access_token,
                    },
                )

            new_token = payload.get("access_token")
            expires_in = int(payload.get("expires_in", 60 * 86400))
            if new_token:
                self.access_token = new_token
                return TokenRefreshResult(
                    True,
                    new_token,
                    expires_in,
                    f"Long-lived token úspěšně obnoven (platnost ~{expires_in // 86400} dní).",
                )
            msg = f"API nevrátilo nový access_token: {payload}"
            send_alert_webhook(self.alert_webhook_url, "IG Token Refresh Error", msg, self.http)
            return TokenRefreshResult(False, None, None, msg)
        except HttpApiError as exc:
            msg = f"Obnova Instagram tokenu selhala: {exc}"
            logger.error(msg)
            send_alert_webhook(self.alert_webhook_url, "IG Token Refresh Failed", msg, self.http)
            return TokenRefreshResult(False, None, None, msg)

    def collect_project(
        self,
        repo: AnalyticsRepository,
        *,
        project_id: str,
        ig_account_id: str,
        now: datetime | None = None,
    ) -> InstagramCollectResult:
        """Stáhne profilové metriky, seznam příspěvků a pořídí hodinový snapshot čerstvých příspěvků."""
        if not self.access_token or not ig_account_id:
            raise ValueError("Pro InstagramCollector jsou vyžadovány access_token a ig_account_id.")

        capture_dt = now or datetime.now(timezone.utc)
        captured_iso = capture_dt.replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
        today_str = capture_dt.strftime("%Y-%m-%d")

        # 1. Denní snapshot profilu (followers_count, media_count)
        profile = self.http.get_json(
            f"{self.graph_base}/{ig_account_id}",
            params={
                "fields": "id,username,followers_count,media_count",
                "access_token": self.access_token,
            },
        )
        profile_views = self._fetch_account_profile_views(ig_account_id)
        repo.upsert_social_account_daily(
            [
                (
                    project_id,
                    "instagram",
                    today_str,
                    int(profile.get("followers_count", 0)),
                    int(profile.get("media_count", 0)),
                    profile_views,
                )
            ]
        )

        # 2. Příspěvky, karusely a Reels
        media_resp = self.http.get_json(
            f"{self.graph_base}/{ig_account_id}/media",
            params={
                "fields": "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count",
                "limit": 50,
                "access_token": self.access_token,
            },
        )
        media_items: list[dict[str, Any]] = media_resp.get("data", [])

        post_rows: list[tuple[Any, ...]] = []
        snapshot_rows: list[tuple[Any, ...]] = []
        cutoff_dt = capture_dt - timedelta(days=self.snapshot_window_days)

        for item in media_items:
            media_id = str(item["id"])
            published_raw = str(item.get("timestamp", utc_now_iso()))
            published_dt = _parse_ig_timestamp(published_raw)
            published_iso = published_dt.strftime("%Y-%m-%d %H:%M:%S")

            media_product = str(item.get("media_product_type", "")).upper()
            media_type = "REELS" if media_product == "REELS" else str(item.get("media_type", "IMAGE")).upper()
            caption = (item.get("caption") or "").strip().replace("\n", " ")[:300]

            post_rows.append(
                (
                    media_id,
                    project_id,
                    "instagram",
                    published_iso,
                    caption,
                    item.get("permalink"),
                    media_type,
                )
            )

            # Hodinový snapshot ukládáme u příspěvků mladších než `snapshot_window_days` (výchozí 7 dní)
            if published_dt >= cutoff_dt:
                insights = self._fetch_media_insights(media_id)
                snapshot_rows.append(
                    (
                        media_id,
                        captured_iso,
                        int(item.get("like_count", 0)),
                        int(item.get("comments_count", 0)),
                        int(insights.get("shares", 0)),
                        int(insights.get("saved", 0)),
                        int(insights.get("reach", 0)),
                        int(insights.get("views", 0)),
                    )
                )

        if post_rows:
            repo.upsert_social_posts(post_rows)
        if snapshot_rows:
            repo.insert_social_snapshots_bulk(snapshot_rows)

        return InstagramCollectResult(
            project_id=project_id,
            posts_synced=len(post_rows),
            snapshots_written=len(snapshot_rows),
            account_daily_written=1,
        )

    def _fetch_media_insights(self, media_id: str) -> dict[str, int]:
        """Stáhne aktuální metriky příspěvku (views, reach, saved, shares, total_interactions)."""
        try:
            resp = self.http.get_json(
                f"{self.graph_base}/{media_id}/insights",
                params={
                    "metric": ",".join(CURRENT_MEDIA_INSIGHT_METRICS),
                    "access_token": self.access_token,
                },
            )
        except HttpApiError as exc:
            logger.warning("Nepodařilo se načíst insights pro media %s: %s", media_id, exc)
            return {}

        result: dict[str, int] = {}
        for entry in resp.get("data", []):
            name = entry.get("name")
            values = entry.get("values") or []
            if name and values:
                val = values[0].get("value", 0)
                if isinstance(val, (int, float)):
                    result[str(name)] = int(val)
        return result

    def _fetch_account_profile_views(self, ig_account_id: str) -> int:
        try:
            resp = self.http.get_json(
                f"{self.graph_base}/{ig_account_id}/insights",
                params={
                    "metric": "profile_views",
                    "period": "day",
                    "access_token": self.access_token,
                },
            )
            data = resp.get("data") or []
            if data and data[0].get("values"):
                return int(data[0]["values"][-1].get("value", 0))
        except HttpApiError as exc:
            logger.debug("profile_views nejsou dostupné (např. účet < 100 sledujících): %s", exc)
        return 0


def _parse_ig_timestamp(raw: str) -> datetime:
    cleaned = raw.strip().replace("Z", "+00:00")
    if len(cleaned) >= 5 and (cleaned[-5] in ("+", "-")) and cleaned[-3] != ":":
        cleaned = f"{cleaned[:-2]}:{cleaned[-2:]}"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
