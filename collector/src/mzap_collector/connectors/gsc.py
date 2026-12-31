"""Google Search Console API konektor (denní sběr dotazů, stránek, pozic, kliků a CTR)."""

from __future__ import annotations

import base64
import json
import logging
import urllib.parse
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from ..db.repository import AnalyticsRepository
from .http_client import JsonHttpClient

logger = logging.getLogger(__name__)

GSC_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
GSC_API_BASE = "https://www.googleapis.com/webmasters/v3/sites"


@dataclass
class GscCollectResult:
    project_id: str
    rows_upserted: int
    start_date: str
    end_date: str


def parse_service_account_json(raw: str) -> dict[str, Any]:
    """Načte Google Service Account JSON buď přímo jako JSON řetězec, nebo jako Base64."""
    text = raw.strip()
    if not text.startswith("{"):
        text = base64.b64decode(text).decode("utf-8").strip()
    parsed = json.loads(text)
    if not isinstance(parsed, dict) or "client_email" not in parsed or "private_key" not in parsed:
        raise ValueError("GSC_SERVICE_ACCOUNT_JSON neobsahuje platný Google Service Account JSON.")
    return parsed


class GoogleSearchConsoleCollector:
    """Denní sběr `date × query × page` dat z Google Search Console API (0 Kč)."""

    def __init__(
        self,
        *,
        access_token: str = "",
        service_account_file: str = "",
        service_account_json: str = "",
        http: JsonHttpClient | None = None,
    ) -> None:
        self._access_token = access_token
        self.service_account_file = service_account_file
        self.service_account_json = service_account_json
        self.http = http or JsonHttpClient(timeout_seconds=30)

    def _resolve_bearer_token(self) -> str:
        if self._access_token:
            return self._access_token
        if not self.service_account_file and not self.service_account_json:
            raise ValueError(
                "Pro GoogleSearchConsoleCollector nastav GSC_ACCESS_TOKEN, "
                "GSC_SERVICE_ACCOUNT_JSON nebo GSC_SERVICE_ACCOUNT_FILE."
            )
        try:
            from google.auth.transport.requests import Request  # type: ignore[import-not-found]
            from google.oauth2 import service_account  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Pro přihlášení přes Google Service Account JSON nainstaluj `google-auth` "
                "(součást collector/requirements.txt)."
            ) from exc

        if self.service_account_json:
            info = parse_service_account_json(self.service_account_json)
            creds = service_account.Credentials.from_service_account_info(
                info,
                scopes=[GSC_SCOPE],
            )
        else:
            creds = service_account.Credentials.from_service_account_file(
                self.service_account_file,
                scopes=[GSC_SCOPE],
            )
        creds.refresh(Request())
        if not creds.token:
            raise RuntimeError("Nepodařilo se získat OAuth access token ze Service Accountu.")
        return str(creds.token)

    def collect_project(
        self,
        repo: AnalyticsRepository,
        *,
        project_id: str,
        site_url: str,
        lookback_days: int = 3,
        today: date | None = None,
    ) -> GscCollectResult:
        """Stáhne data z GSC (GSC má typicky ~2 dny zpoždění, proto lookback >= 3 dny)."""
        token = self._resolve_bearer_token()
        ref_day = today or date.today()
        end_d = ref_day - timedelta(days=1)
        start_d = ref_day - timedelta(days=max(lookback_days, 1))

        encoded_site = urllib.parse.quote(site_url, safe="")
        endpoint = f"{GSC_API_BASE}/{encoded_site}/searchAnalytics/query"

        payload = {
            "startDate": start_d.isoformat(),
            "endDate": end_d.isoformat(),
            "dimensions": ["date", "query", "page"],
            "rowLimit": 5000,
        }
        response = self.http.post_json(
            endpoint,
            payload=payload,
            headers={"Authorization": f"Bearer {token}"},
        )

        rows_to_upsert: list[tuple[Any, ...]] = []
        for item in response.get("rows", []):
            keys = item.get("keys") or []
            if len(keys) < 3:
                continue
            metric_date, query_text, page_url = str(keys[0]), str(keys[1]), str(keys[2])
            rows_to_upsert.append(
                (
                    project_id,
                    metric_date,
                    query_text[:400],
                    page_url[:400],
                    int(round(float(item.get("clicks", 0)))),
                    int(round(float(item.get("impressions", 0)))),
                    round(float(item.get("ctr", 0.0)), 6),
                    round(float(item.get("position", 0.0)), 2),
                )
            )

        if rows_to_upsert:
            repo.upsert_seo_gsc_daily(rows_to_upsert)

        return GscCollectResult(
            project_id=project_id,
            rows_upserted=len(rows_to_upsert),
            start_date=start_d.isoformat(),
            end_date=end_d.isoformat(),
        )
