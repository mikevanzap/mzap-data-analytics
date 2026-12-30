"""Testy výpočtu diferencí snapshotů, heatmap, SEO příležitostí a korelace IG -> Web."""

from __future__ import annotations

import unittest

from mzap_collector.analytics.aggregator import AnalyticsAggregator, compute_snapshot_deltas
from mzap_collector.config import find_repo_root
from mzap_collector.db.repository import AnalyticsRepository
from mzap_collector.db.sqlite_adapter import SqliteAdapter
from mzap_collector.seed import seed_demo_data


class TestAnalyticsAggregator(unittest.TestCase):
    def setUp(self) -> None:
        schema_path = find_repo_root() / "docs" / "schema.sql"
        self.db = SqliteAdapter(":memory:", schema_path)
        self.db.init_schema()
        self.repo = AnalyticsRepository(self.db)

    def tearDown(self) -> None:
        self.db.close()

    def test_compute_snapshot_deltas_handles_monotonic_and_decreases(self) -> None:
        snaps = [
            {
                "post_id": "p1",
                "captured_at": "2026-12-01 18:00:00",
                "likes_count": 10,
                "comments_count": 2,
                "shares_count": 1,
                "saved_count": 3,
                "reach_count": 120,
                "views_count": 200,
            },
            {
                "post_id": "p1",
                "captured_at": "2026-12-01 19:00:00",
                "likes_count": 25,
                "comments_count": 4,
                "shares_count": 2,
                "saved_count": 5,
                "reach_count": 260,
                "views_count": 410,
            },
            {
                # Simulace drobného poklesu lajků (odliknutí) — delta musí zůstat 0, ne záporná
                "post_id": "p1",
                "captured_at": "2026-12-01 20:00:00",
                "likes_count": 24,
                "comments_count": 4,
                "shares_count": 2,
                "saved_count": 6,
                "reach_count": 270,
                "views_count": 430,
            },
        ]
        deltas = compute_snapshot_deltas(snaps)
        self.assertEqual(len(deltas), 3)
        self.assertEqual(deltas[0]["delta_likes"], 10)
        self.assertEqual(deltas[1]["delta_likes"], 15)
        self.assertEqual(deltas[1]["delta_views"], 210)
        self.assertEqual(deltas[2]["delta_likes"], 0)
        self.assertEqual(deltas[2]["delta_saved"], 1)

    def test_dashboard_overview_and_post_lifecycle(self) -> None:
        seed_demo_data(self.repo, days=30)
        agg = AnalyticsAggregator(self.repo)

        overview = agg.build_dashboard_overview("edouard-camians", days=30)
        self.assertEqual(overview["project"]["id"], "edouard-camians")
        self.assertGreater(overview["kpis"]["web_visits"], 0)
        self.assertGreater(overview["kpis"]["seo_clicks"], 0)
        self.assertGreater(overview["kpis"]["ig_views"], 0)
        self.assertEqual(len(overview["heatmaps"]["web_visits"]), 7 * 24)
        self.assertEqual(len(overview["heatmaps"]["ig_delta_interactions"]), 7 * 24)
        self.assertGreater(len(overview["seo"]["opportunities"]), 0)
        self.assertGreater(len(overview["audience"]["formats"]), 0)

        first_post_id = overview["posts"][0]["id"]
        lifecycle = agg.build_post_lifecycle(first_post_id)
        self.assertEqual(lifecycle["post"]["id"], first_post_id)
        self.assertGreater(len(lifecycle["points"]), 5)


if __name__ == "__main__":
    unittest.main()
