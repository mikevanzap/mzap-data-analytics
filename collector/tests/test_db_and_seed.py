"""Testy databázové vrstvy (SQLite + schema.sql), idempotence a multi-project seederu."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mzap_collector.config import find_repo_root
from mzap_collector.db.repository import AnalyticsRepository
from mzap_collector.db.sqlite_adapter import SqliteAdapter
from mzap_collector.seed import seed_demo_data


class TestDbAndSeed(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.schema_path = find_repo_root() / "docs" / "schema.sql"
        self.db = SqliteAdapter(self.db_path, self.schema_path)
        self.repo = AnalyticsRepository(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_init_schema_is_idempotent(self) -> None:
        self.db.init_schema()
        self.db.init_schema()
        projects = self.repo.list_projects()
        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0]["id"], "edouard-camians")

    def test_seed_creates_two_isolated_projects(self) -> None:
        self.db.init_schema()
        summary = seed_demo_data(self.repo, days=30)
        self.assertEqual(summary.projects_seeded, 2)
        self.assertGreater(summary.web_events, 500)
        self.assertGreater(summary.social_snapshots, 200)
        self.assertGreater(summary.seo_rows, 200)

        projects = self.repo.list_projects()
        self.assertEqual([p["id"] for p in projects], ["edouard-camians", "mzapdata"])

        eddie_posts = self.repo.get_social_posts("edouard-camians")
        mzap_posts = self.repo.get_social_posts("mzapdata")
        self.assertTrue(all(p["project_id"] == "edouard-camians" for p in eddie_posts))
        self.assertTrue(all(p["project_id"] == "mzapdata" for p in mzap_posts))


if __name__ == "__main__":
    unittest.main()
