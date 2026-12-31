"""CLI vstupní bod pro MZAPDataAnalytics collector & lokální API server.

Příkazy:
  init-db         Inicializuje databázové schéma (SQLite nebo Azure SQL Free)
  seed            Naplní lokální DB realistickými multi-project daty pro vývoj
  collect         Spustí 100% automatický sběr (IG + GSC + volitelně FB) pro všechny projekty
  refresh-tokens  Zkontroluje platnost 60denního IG/Meta tokenu a případně jej obnoví
  serve           Spustí lokální Read + Bez-cookie Ingest API server
  summary         Vypíše rychlý přehled KPI ze zvoleného projektu do konzole
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Sequence

from .analytics.aggregator import AnalyticsAggregator
from .api_server import run_api_server
from .config import Settings
from .connectors.facebook import FacebookPageCollector
from .connectors.gsc import GoogleSearchConsoleCollector
from .connectors.instagram import InstagramCollector
from .db import create_adapter
from .db.repository import AnalyticsRepository
from .seed import seed_demo_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mzap-collector",
        description="MZAPDataAnalytics — Multi-Project Web, SEO & Social Analytics Collector",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Podrobnější logování (DEBUG)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Idempotentně inicializuje databázové schéma a synchronizuje projekty.")
    sub.add_parser("sync-projects", help="Synchronizuje registrované projekty z projects.json do databáze.")

    p_seed = sub.add_parser("seed", help="Vygeneruje realistická testovací data pro lokální vývoj.")
    p_seed.add_argument("--days", type=int, default=60, help="Počet dní historie (výchozí: 60)")
    p_seed.add_argument("--no-reset", action="store_true", help="Nemazat stávající data před seedem")

    p_collect = sub.add_parser("collect", help="Spustí automatický sběr (IG + GSC + volitelně FB).")
    p_collect.add_argument("--project-id", default="", help="Omezit sběr na konkrétní project_id")

    p_refresh = sub.add_parser("refresh-tokens", help="Zkontroluje a obnoví long-lived IG/Meta token.")
    p_refresh.add_argument(
        "--instagram-login",
        action="store_true",
        help="Použít endpoint pro přímý Instagram Login místo Meta Graph fb_exchange_token",
    )

    p_serve = sub.add_parser("serve", help="Spustí lokální Dashboard Read API & Bez-cookie Ingest API.")
    p_serve.add_argument("--host", default="", help="Přepíše API_HOST")
    p_serve.add_argument("--port", type=int, default=0, help="Přepíše API_PORT")

    p_summary = sub.add_parser("summary", help="Vypíše KPI souhrn projektu v JSON.")
    p_summary.add_argument("--project-id", default="edouard-camians")
    p_summary.add_argument("--days", type=int, default=30)

    return parser


def sync_projects_from_file(repo: AnalyticsRepository, settings: Settings, logger: logging.Logger) -> int:
    """Idempotentně zaregistruje projekty z `projects.json` (zachová existující ig_account_id/fb_page_id)."""
    cfg_path = settings.repo_root / "projects.json"
    if not cfg_path.is_file():
        return 0
    items = json.loads(cfg_path.read_text(encoding="utf-8"))
    synced = 0
    for item in items:
        pid = str(item["id"])
        existing = repo.get_project(pid)
        repo.upsert_project(
            project_id=pid,
            name=str(item["name"]),
            domain=str(item["domain"]),
            default_lang=str(item.get("default_lang", "cs")),
            gsc_site_url=item.get("gsc_site_url") or (existing.get("gsc_site_url") if existing else None),
            ig_account_id=item.get("ig_account_id") or (existing.get("ig_account_id") if existing else None),
            fb_page_id=item.get("fb_page_id") or (existing.get("fb_page_id") if existing else None),
        )
        synced += 1
    logger.info("Synchronizováno %d projektů z %s.", synced, cfg_path.name)
    return synced


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger("mzap_collector")
    settings = Settings.from_env()

    with create_adapter(settings) as db:
        repo = AnalyticsRepository(db)

        if args.command == "init-db":
            db.init_schema()
            sync_projects_from_file(repo, settings, logger)
            logger.info("Databázové schéma (%s) připraveno.", db.dialect)
            return 0

        if args.command == "sync-projects":
            db.init_schema()
            sync_projects_from_file(repo, settings, logger)
            return 0

        if args.command == "seed":
            db.init_schema()
            summary = seed_demo_data(repo, reset=not args.no_reset, days=args.days)
            logger.info(
                "Seed hotov: %d projekty, %d web_events, %d seo_rows, %d posts, %d snapshots, %d account_daily.",
                summary.projects_seeded,
                summary.web_events,
                summary.seo_rows,
                summary.social_posts,
                summary.social_snapshots,
                summary.account_daily_rows,
            )
            return 0

        if args.command == "refresh-tokens":
            ig = InstagramCollector(
                access_token=settings.ig_access_token,
                api_version=settings.ig_api_version,
                app_id=settings.ig_app_id,
                app_secret=settings.ig_app_secret,
                alert_webhook_url=settings.alert_webhook_url,
            )
            res = ig.check_and_refresh_token(
                expires_at_iso=settings.ig_token_expires_at,
                threshold_days=settings.token_refresh_threshold_days,
                use_instagram_login=args.instagram_login,
            )
            logger.info("Výsledek obnovy tokenu: %s", res.message)
            return 0 if (res.refreshed or res.access_token) else 1

        if args.command == "collect":
            db.init_schema()
            sync_projects_from_file(repo, settings, logger)
            projects = repo.list_projects()
            if args.project_id:
                projects = [p for p in projects if p["id"] == args.project_id]

            if not projects:
                logger.warning("Nebyl nalezen žádný projekt ke sběru.")
                return 0

            for proj in projects:
                pid = str(proj["id"])
                ig_account = proj.get("ig_account_id") or (
                    settings.ig_account_id if pid == "edouard-camians" else ""
                )
                if settings.ig_access_token and ig_account:
                    try:
                        ig = InstagramCollector(
                            access_token=settings.ig_access_token,
                            api_version=settings.ig_api_version,
                            snapshot_window_days=settings.ig_snapshot_window_days,
                            app_id=settings.ig_app_id,
                            app_secret=settings.ig_app_secret,
                            alert_webhook_url=settings.alert_webhook_url,
                        )
                        ig.check_and_refresh_token(
                            expires_at_iso=settings.ig_token_expires_at,
                            threshold_days=settings.token_refresh_threshold_days,
                        )
                        ig_res = ig.collect_project(repo, project_id=pid, ig_account_id=str(ig_account))
                        logger.info("IG [%s]: %s", pid, ig_res)
                    except Exception as exc:
                        logger.error("IG [%s] selhal (pokračuji dalším konektorem): %s", pid, exc)
                else:
                    logger.info("IG [%s]: přeskočeno (chybí IG_ACCESS_TOKEN nebo ig_account_id).", pid)

                gsc_site = proj.get("gsc_site_url")
                if gsc_site and (
                    settings.gsc_access_token
                    or settings.gsc_service_account_json
                    or settings.gsc_service_account_file
                ):
                    try:
                        gsc = GoogleSearchConsoleCollector(
                            access_token=settings.gsc_access_token,
                            service_account_file=settings.gsc_service_account_file,
                            service_account_json=settings.gsc_service_account_json,
                        )
                        gsc_res = gsc.collect_project(
                            repo,
                            project_id=pid,
                            site_url=str(gsc_site),
                            lookback_days=settings.gsc_lookback_days,
                        )
                        logger.info("GSC [%s]: %s", pid, gsc_res)
                    except Exception as exc:
                        logger.warning("GSC [%s] přeskočeno / chyba (nemá oprávnění nebo zatím bez dat): %s", pid, exc)
                else:
                    logger.info("GSC [%s]: přeskočeno (chybí GSC credentials nebo gsc_site_url).", pid)

                fb_page = proj.get("fb_page_id") or settings.fb_page_id
                if settings.fb_page_access_token and fb_page:
                    try:
                        fb = FacebookPageCollector(
                            page_access_token=settings.fb_page_access_token,
                            api_version=settings.ig_api_version,
                            snapshot_window_days=settings.ig_snapshot_window_days,
                        )
                        fb_res = fb.collect_project(repo, project_id=pid, fb_page_id=str(fb_page))
                        logger.info("FB [%s]: %s", pid, fb_res)
                    except Exception as exc:
                        logger.error("FB [%s] selhal: %s", pid, exc)

            return 0

        if args.command == "serve":
            db.init_schema()
            sync_projects_from_file(repo, settings, logger)
            effective_settings = Settings(
                **{
                    **settings.__dict__,
                    "api_host": args.host or settings.api_host,
                    "api_port": args.port or settings.api_port,
                }
            )
            run_api_server(effective_settings, db)
            return 0

        if args.command == "summary":
            db.init_schema()
            agg = AnalyticsAggregator(repo)
            overview = agg.build_dashboard_overview(args.project_id, days=args.days)
            print(
                json.dumps(
                    {
                        "project": overview["project"]["id"],
                        "range_days": overview["range_days"],
                        "kpis": overview["kpis"],
                        "best_web_slots": overview["heatmaps"]["best_web_slots"],
                        "best_ig_slots": overview["heatmaps"]["best_ig_slots"],
                        "seo_opportunities_count": len(overview["seo"]["opportunities"]),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
