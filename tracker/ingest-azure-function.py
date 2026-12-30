"""Produkční šablona Azure Functions (Python v2, Consumption Free Grant: 1 mil. volání/měsíc = 0 Kč).

Přijímá anonymní bez-cookie pingy z `mzap-tracker.js` a zapisuje je přímo do Azure SQL Database Free Offer.
Neukládá cookies, neukládá IP adresy a nečte žádné osobní údaje.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

# Poznámka: V produkčním Azure Function App přidej `azure-functions` a `pyodbc` do requirements.txt.
try:
    import azure.functions as func  # type: ignore[import-not-found]
    import pyodbc  # type: ignore[import-not-found]
except ImportError:
    func = None
    pyodbc = None

ALLOWED_DEVICES = {"mobile", "desktop", "tablet"}


def handle_collect_request(body: dict, country_header: str | None = None) -> tuple[int, dict]:
    """Čistá validační a zapisovací logika pro Azure Function HTTP trigger."""
    project_id = str(body.get("project_id") or "").strip()
    path = str(body.get("path") or "/").strip()
    if not project_id or not path.startswith("/"):
        return 400, {"error": "Invalid project_id or path"}

    device = str(body.get("device_type") or "desktop").strip().lower()
    if device not in ALLOWED_DEVICES:
        device = "desktop"

    conn_str = os.environ.get("AZURE_SQL_CONNECTION_STRING", "")
    if not conn_str or pyodbc is None:
        return 500, {"error": "Azure SQL connection is not configured"}

    now_utc = datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
    country = (country_header or body.get("country_code") or "").strip().upper()[:8] or None

    with pyodbc.connect(conn_str, autocommit=True) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.web_events (
                project_id, occurred_at, path, referrer_host,
                utm_source, utm_medium, utm_campaign, device_type, country_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id[:64],
                now_utc,
                path[:512],
                (str(body.get("referrer_host") or "").strip()[:255] or None),
                (str(body.get("utm_source") or "").strip()[:100] or None),
                (str(body.get("utm_medium") or "").strip()[:100] or None),
                (str(body.get("utm_campaign") or "").strip()[:150] or None),
                device,
                country,
            ),
        )
    return 202, {"ok": True}


if func is not None:
    app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

    @app.route(route="collect", methods=["POST", "OPTIONS"])
    def collect(req: "func.HttpRequest") -> "func.HttpResponse":
        cors_headers = {
            "Access-Control-Allow-Origin": os.environ.get("API_CORS_ORIGIN", "*"),
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
            "Cache-Control": "no-store",
        }
        if req.method == "OPTIONS":
            return func.HttpResponse(status_code=204, headers=cors_headers)

        try:
            body = req.get_json()
        except ValueError:
            return func.HttpResponse(
                json.dumps({"error": "Invalid JSON"}),
                status_code=400,
                mimetype="application/json",
                headers=cors_headers,
            )

        country = req.headers.get("CF-IPCountry") or req.headers.get("X-Country-Code")
        status, payload = handle_collect_request(body, country_header=country)
        return func.HttpResponse(
            json.dumps(payload),
            status_code=status,
            mimetype="application/json",
            headers=cors_headers,
        )
