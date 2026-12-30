"""Lokální HTTP API server: Dashboard Read API + Bez-cookie Web Tracker Ingest API.

Nepoužívá žádné cookies, neukládá IP adresy a funguje nad libovolným DatabaseAdapterem
(lokální SQLite i Azure SQL Free).
"""

from __future__ import annotations

import json
import logging
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import __version__
from .analytics.aggregator import AnalyticsAggregator
from .config import Settings
from .db.base import DatabaseAdapter
from .db.repository import AnalyticsRepository

logger = logging.getLogger(__name__)

ALLOWED_DEVICES = {"mobile", "desktop", "tablet"}


def create_api_server(
    db: DatabaseAdapter,
    *,
    host: str = "127.0.0.1",
    port: int = 8787,
    cors_origin: str = "*",
    api_token: str = "",
) -> ThreadingHTTPServer:
    """Vytvoří nakonfigurovaný ThreadingHTTPServer připravený ke spuštění nebo testování."""
    repo = AnalyticsRepository(db)
    aggregator = AnalyticsAggregator(repo)

    allowed_origins = {
        o.strip().rstrip("/") for o in cors_origin.split(",") if o.strip()
    }

    class AnalyticsRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            logger.info("%s - %s", self.address_string(), format % args)

        def _is_ingest_path(self) -> bool:
            path = urllib.parse.urlsplit(self.path).path.rstrip("/") or "/"
            return path in ("/api/collect", "/api/ingest")

        def _send_cors_headers(self) -> None:
            origin = (self.headers.get("Origin") or "").strip().rstrip("/")
            if self._is_ingest_path() or "*" in allowed_origins or not allowed_origins:
                # Anonymní bez-cookie ingest (/api/collect) pracuje s credentials: "omit" z libovolného sledovaného webu
                allow_origin = origin or "*"
            elif origin and origin in allowed_origins:
                allow_origin = origin
            else:
                allow_origin = next(iter(allowed_origins))

            self.send_header("Access-Control-Allow-Origin", allow_origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Api-Key")
            # Explicitně garantujeme bez-cookie provoz a žádné cacheování citlivých statistik
            self.send_header("Cache-Control", "no-store")

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(status)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _check_read_auth(self) -> bool:
            if not api_token:
                return True
            header_key = self.headers.get("X-Api-Key", "")
            auth = self.headers.get("Authorization", "")
            bearer = auth[7:].strip() if auth.startswith("Bearer ") else ""
            return header_key == api_token or bearer == api_token

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path.rstrip("/") or "/"
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {"status": "ok", "version": __version__, "db_dialect": db.dialect},
                )
                return

            if not self._check_read_auth():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return

            try:
                if path == "/api/projects":
                    self._send_json(HTTPStatus.OK, {"projects": repo.list_projects()})
                    return

                if path == "/api/dashboard":
                    project_id = (qs.get("project_id") or ["edouard-camians"])[0]
                    days = _parse_int((qs.get("days") or ["30"])[0], default=30, minimum=1, maximum=365)
                    tz_offset = _parse_int(
                        (qs.get("tz_offset") or ["1"])[0], default=1, minimum=-12, maximum=14
                    )
                    data = aggregator.build_dashboard_overview(
                        project_id, days=days, tz_offset_hours=tz_offset
                    )
                    self._send_json(HTTPStatus.OK, data)
                    return

                if path.startswith("/api/posts/") and path.endswith("/lifecycle"):
                    post_id = urllib.parse.unquote(path[len("/api/posts/") : -len("/lifecycle")])
                    tz_offset = _parse_int(
                        (qs.get("tz_offset") or ["1"])[0], default=1, minimum=-12, maximum=14
                    )
                    data = aggregator.build_post_lifecycle(post_id, tz_offset_hours=tz_offset)
                    self._send_json(HTTPStatus.OK, data)
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint not found: {path}"})
            except KeyError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            except Exception as exc:
                logger.exception("Chyba při zpracování GET %s", path)
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path.rstrip("/") or "/"

            if path not in ("/api/collect", "/api/ingest"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint not found: {path}"})
                return

            try:
                content_len = int(self.headers.get("Content-Length", "0"))
                if content_len <= 0 or content_len > 16_384:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Neplatná velikost payloadu."})
                    return
                raw_body = self.rfile.read(content_len).decode("utf-8")
                payload = json.loads(raw_body)
                if not isinstance(payload, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Očekáván JSON objekt."})
                    return

                project_id = str(payload.get("project_id") or "").strip()
                page_path = str(payload.get("path") or "/").strip()
                if not project_id or not page_path.startswith("/"):
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Povinná pole: `project_id` a `path` začínající '/'."},
                    )
                    return

                if not repo.get_project(project_id):
                    self._send_json(
                        HTTPStatus.NOT_FOUND,
                        {"error": f"Neznámý projekt: {project_id}"},
                    )
                    return

                device = str(payload.get("device_type") or "desktop").strip().lower()
                if device not in ALLOWED_DEVICES:
                    device = "desktop"

                # Země volitelně z Cloudflare hlavičky (bez ukládání IP adresy!)
                country = (
                    self.headers.get("CF-IPCountry")
                    or payload.get("country_code")
                    or None
                )
                if country:
                    country = str(country).strip().upper()[:8]

                repo.insert_web_event(
                    project_id=project_id,
                    path=page_path,
                    referrer_host=_clean_opt(payload.get("referrer_host")),
                    utm_source=_clean_opt(payload.get("utm_source")),
                    utm_medium=_clean_opt(payload.get("utm_medium")),
                    utm_campaign=_clean_opt(payload.get("utm_campaign")),
                    device_type=device,
                    country_code=country,
                )
                self._send_json(HTTPStatus.ACCEPTED, {"ok": True})
            except json.JSONDecodeError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Neplatný JSON."})
            except Exception as exc:
                logger.exception("Chyba při zpracování POST %s", path)
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    return ThreadingHTTPServer((host, port), AnalyticsRequestHandler)


def run_api_server(settings: Settings, db: DatabaseAdapter) -> None:
    server = create_api_server(
        db,
        host=settings.api_host,
        port=settings.api_port,
        cors_origin=settings.api_cors_origin,
        api_token=settings.dashboard_api_token,
    )
    logger.info(
        "MZAPDataAnalytics API běží na http://%s:%s (DB=%s)",
        settings.api_host,
        settings.api_port,
        db.dialect,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Ukončuji API server...")
    finally:
        server.server_close()


def _clean_opt(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s or None


def _parse_int(raw: str, *, default: int, minimum: int, maximum: int) -> int:
    try:
        v = int(raw)
        return max(minimum, min(maximum, v))
    except ValueError:
        return default
