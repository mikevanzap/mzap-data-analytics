"""End-to-end HTTP testy pro lokální Dashboard Read API a Bez-cookie Web Ingest API."""

from __future__ import annotations

import http.client
import json
import threading
import unittest

from mzap_collector.api_server import create_api_server
from mzap_collector.config import find_repo_root
from mzap_collector.db.repository import AnalyticsRepository
from mzap_collector.db.sqlite_adapter import SqliteAdapter
from mzap_collector.seed import seed_demo_data


class TestApiServer(unittest.TestCase):
    def setUp(self) -> None:
        schema_path = find_repo_root() / "docs" / "schema.sql"
        self.db = SqliteAdapter(":memory:", schema_path)
        self.db.init_schema()
        self.repo = AnalyticsRepository(self.db)
        seed_demo_data(self.repo, days=14)

        self.server = create_api_server(
            self.db,
            host="127.0.0.1",
            port=0,
            cors_origin="https://analytics.mzapdata.com,http://127.0.0.1:5173",
        )
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.db.close()

    def _request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], dict]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            req_headers = dict(headers or {})
            payload = None
            if body is not None:
                payload = json.dumps(body).encode("utf-8")
                req_headers["Content-Type"] = "application/json"
            conn.request(method, path, body=payload, headers=req_headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            resp_headers = {k: v for k, v in resp.getheaders()}
            return resp.status, resp_headers, json.loads(raw) if raw else {}
        finally:
            conn.close()

    def test_health_projects_and_dashboard(self) -> None:
        status, headers, health = self._request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")
        self.assertNotIn("Set-Cookie", headers)

        status, _, proj_resp = self._request("GET", "/api/projects")
        self.assertEqual(status, 200)
        self.assertEqual(len(proj_resp["projects"]), 2)

        status, _, dash = self._request("GET", "/api/dashboard?project_id=edouard-camians&days=14")
        self.assertEqual(status, 200)
        self.assertEqual(dash["project"]["id"], "edouard-camians")
        self.assertGreater(dash["kpis"]["web_visits"], 0)

        post_id = dash["posts"][0]["id"]
        status, _, lifecycle = self._request("GET", f"/api/posts/{post_id}/lifecycle")
        self.assertEqual(status, 200)
        self.assertEqual(lifecycle["post"]["id"], post_id)

    def test_cookieless_web_ingest_increments_visits_without_cookies(self) -> None:
        _, _, before = self._request("GET", "/api/dashboard?project_id=edouard-camians&days=14")
        visits_before = before["kpis"]["web_visits"]

        status, headers, resp_json = self._request(
            "POST",
            "/api/collect",
            body={
                "project_id": "edouard-camians",
                "path": "/vystavy",
                "referrer_host": "l.instagram.com",
                "utm_source": "instagram",
                "utm_medium": "bio",
                "utm_campaign": "test-live",
                "device_type": "mobile",
            },
            headers={"CF-IPCountry": "CZ"},
        )
        self.assertEqual(status, 202)
        self.assertTrue(resp_json["ok"])
        self.assertNotIn("Set-Cookie", headers)

        _, _, after = self._request("GET", "/api/dashboard?project_id=edouard-camians&days=14")
        self.assertEqual(after["kpis"]["web_visits"], visits_before + 1)

    def test_multi_origin_cors_separates_dashboard_and_ingest(self) -> None:
        status, headers, _ = self._request(
            "GET",
            "/api/projects",
            headers={"Origin": "https://analytics.mzapdata.com"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://analytics.mzapdata.com")

        # Veřejný bez-cookie ingest přijímá ping z libovolného sledovaného webu (např. edouard-camians.com)
        status, headers, _ = self._request(
            "POST",
            "/api/collect",
            body={"project_id": "edouard-camians", "path": "/"},
            headers={"Origin": "https://edouard-camians.com"},
        )
        self.assertEqual(status, 202)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://edouard-camians.com")


if __name__ == "__main__":
    unittest.main()
