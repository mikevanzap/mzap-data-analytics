"""Mockované testy API konektorů (Instagram Graph API, token refresh, GSC, Facebook)."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timezone
from typing import Any

from mzap_collector.config import find_repo_root
from mzap_collector.connectors.gsc import GoogleSearchConsoleCollector, parse_service_account_json
from mzap_collector.connectors.instagram import CURRENT_MEDIA_INSIGHT_METRICS, InstagramCollector
from mzap_collector.db.repository import AnalyticsRepository
from mzap_collector.db.sqlite_adapter import SqliteAdapter


class FakeHttpClient:
    def __init__(self, responses: dict[str, dict[str, Any]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        self.calls.append(("GET", url, params))
        for key, resp in self.responses.items():
            if key in url:
                return resp
        return {}

    def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        self.calls.append(("POST", url, payload))
        for key, resp in self.responses.items():
            if key in url:
                return resp
        return {}


class TestConnectors(unittest.TestCase):
    def setUp(self) -> None:
        schema_path = find_repo_root() / "docs" / "schema.sql"
        self.db = SqliteAdapter(":memory:", schema_path)
        self.db.init_schema()
        self.repo = AnalyticsRepository(self.db)

    def tearDown(self) -> None:
        self.db.close()

    def test_instagram_uses_only_current_metrics_not_legacy(self) -> None:
        self.assertNotIn("impressions", CURRENT_MEDIA_INSIGHT_METRICS)
        self.assertNotIn("plays", CURRENT_MEDIA_INSIGHT_METRICS)
        self.assertIn("views", CURRENT_MEDIA_INSIGHT_METRICS)
        self.assertIn("reach", CURRENT_MEDIA_INSIGHT_METRICS)
        self.assertIn("saved", CURRENT_MEDIA_INSIGHT_METRICS)
        self.assertIn("shares", CURRENT_MEDIA_INSIGHT_METRICS)

    def test_instagram_collect_and_hourly_snapshot_window(self) -> None:
        now = datetime(2026, 12, 30, 18, 0, 0, tzinfo=timezone.utc)
        fake_http = FakeHttpClient(
            {
                "/media": {
                    "data": [
                        {
                            "id": "ig_fresh_1",
                            "caption": "Nový Reel z výstavy",
                            "media_type": "VIDEO",
                            "media_product_type": "REELS",
                            "permalink": "https://instagram.com/reel/ig_fresh_1/",
                            "timestamp": "2026-12-29T16:00:00+0000",
                            "like_count": 88,
                            "comments_count": 9,
                        },
                        {
                            "id": "ig_old_2",
                            "caption": "Starší fotka mimo 7denní okno",
                            "media_type": "IMAGE",
                            "permalink": "https://instagram.com/p/ig_old_2/",
                            "timestamp": "2026-12-01T10:00:00+0000",
                            "like_count": 40,
                            "comments_count": 2,
                        },
                    ]
                },
                "/ig_fresh_1/insights": {
                    "data": [
                        {"name": "views", "values": [{"value": 1520}]},
                        {"name": "reach", "values": [{"value": 1090}]},
                        {"name": "saved", "values": [{"value": 34}]},
                        {"name": "shares", "values": [{"value": 17}]},
                    ]
                },
                "/178414/insights": {
                    "data": [{"name": "profile_views", "values": [{"value": 76}]}]
                },
                "/178414": {
                    "id": "178414",
                    "username": "edouardcamians",
                    "followers_count": 1350,
                    "media_count": 55,
                },
            }
        )

        ig = InstagramCollector(access_token="dummy_token", snapshot_window_days=7, http=fake_http)
        res = ig.collect_project(self.repo, project_id="edouard-camians", ig_account_id="178414", now=now)

        self.assertEqual(res.posts_synced, 2)
        self.assertEqual(res.snapshots_written, 1)  # Jen čerstvý příspěvek do 7 dní!
        snaps = self.repo.get_snapshots_for_post("ig_fresh_1")
        self.assertEqual(len(snaps), 1)
        self.assertEqual(snaps[0]["views_count"], 1520)
        self.assertEqual(snaps[0]["saved_count"], 34)

        # Ověření, že API volání insights nikdy neposlalo legacy metriky
        insight_calls = [c for c in fake_http.calls if "/ig_fresh_1/insights" in c[1]]
        self.assertEqual(len(insight_calls), 1)
        metric_param = str((insight_calls[0][2] or {}).get("metric", ""))
        self.assertNotIn("impressions", metric_param)
        self.assertNotIn("plays", metric_param)

    def test_instagram_token_refresh_near_expiry(self) -> None:
        fake_http = FakeHttpClient(
            {"/oauth/access_token": {"access_token": "new_long_token", "expires_in": 5184000}}
        )
        ig = InstagramCollector(
            access_token="old_token",
            app_id="app123",
            app_secret="sec456",
            http=fake_http,
        )
        res = ig.check_and_refresh_token(
            expires_at_iso="2027-01-03T00:00:00Z",
            threshold_days=10,
            now=datetime(2026, 12, 30, 12, 0, 0, tzinfo=timezone.utc),
        )
        self.assertTrue(res.refreshed)
        self.assertEqual(res.access_token, "new_long_token")

    def test_gsc_collector_upserts_daily_rows(self) -> None:
        fake_http = FakeHttpClient(
            {
                "searchAnalytics/query": {
                    "rows": [
                        {
                            "keys": ["2026-12-28", "edouard camian's", "https://edouard-camians.com/"],
                            "clicks": 15,
                            "impressions": 42,
                            "ctr": 0.35714,
                            "position": 1.4,
                        }
                    ]
                }
            }
        )
        gsc = GoogleSearchConsoleCollector(access_token="gsc_dummy_bearer", http=fake_http)
        res = gsc.collect_project(
            self.repo,
            project_id="edouard-camians",
            site_url="sc-domain:edouard-camians.com",
            lookback_days=3,
            today=date(2026, 12, 30),
        )
        self.assertEqual(res.rows_upserted, 1)
        rows = self.repo.get_seo_rows("edouard-camians", "2026-12-01")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["clicks"], 15)

    def test_parse_service_account_json_raw_and_base64(self) -> None:
        import base64
        import json

        sample = json.dumps({"client_email": "gsc@test.iam.gserviceaccount.com", "private_key": "KEY"})
        self.assertEqual(parse_service_account_json(sample)["client_email"], "gsc@test.iam.gserviceaccount.com")
        encoded = base64.b64encode(sample.encode("utf-8")).decode("ascii")
        self.assertEqual(parse_service_account_json(encoded)["client_email"], "gsc@test.iam.gserviceaccount.com")


if __name__ == "__main__":
    unittest.main()
