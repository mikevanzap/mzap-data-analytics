"""Lehký stdlib HTTP klient pro REST API volání a volitelné alert webhooky."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)


class HttpApiError(RuntimeError):
    """Chyba při komunikaci s externím API."""

    def __init__(self, status_code: int, message: str, url: str) -> None:
        super().__init__(f"HTTP {status_code} ({url}): {message}")
        self.status_code = status_code
        self.url = url


class JsonHttpClient:
    """Zero-dependency HTTP klient s podporou GET/POST JSON a snadným mockováním v testech."""

    def __init__(self, timeout_seconds: int = 20) -> None:
        self.timeout_seconds = timeout_seconds

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        full_url = url
        if params:
            query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            sep = "&" if "?" in url else "?"
            full_url = f"{url}{sep}{query}"

        req = urllib.request.Request(full_url, headers=headers or {}, method="GET")
        return self._send(req)

    def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        req_headers = {"Content-Type": "application/json", **(headers or {})}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
        return self._send(req)

    def _send(self, req: urllib.request.Request) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise HttpApiError(exc.code, body[:500], req.full_url) from exc
        except urllib.error.URLError as exc:
            raise HttpApiError(0, str(exc.reason), req.full_url) from exc


def send_alert_webhook(webhook_url: str, title: str, detail: str, http: JsonHttpClient | None = None) -> bool:
    """Pošle stručné upozornění (např. při chybě obnovy tokenu) na nakonfigurovaný webhook."""
    if not webhook_url:
        return False
    client = http or JsonHttpClient(timeout_seconds=10)
    try:
        # Kompatibilní formát pro Discord (`content`) i Slack (`text`)
        message = f"[MZAPDataAnalytics] {title}: {detail}"
        client.post_json(webhook_url, {"content": message, "text": message})
        return True
    except Exception as exc:
        logger.warning("Nepodařilo se odeslat alert webhook: %s", exc)
        return False
