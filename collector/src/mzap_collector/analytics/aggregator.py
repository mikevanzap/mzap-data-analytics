"""Výpočet diferencí snapshotů, heatmap nejlepších časů, SEO příležitostí a korelace IG -> Web."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from ..db.repository import AnalyticsRepository


def parse_utc(ts: Any) -> datetime:
    if isinstance(ts, datetime):
        return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)
    raw = str(ts).strip().replace("T", " ").replace("Z", "")
    dt = datetime.fromisoformat(raw)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def to_local_tz(dt_utc: datetime, tz_offset_hours: int = 1) -> datetime:
    """Převod UTC času do cílového pásma pro čitelnou heatmapu (výchozí CET UTC+1)."""
    return dt_utc.astimezone(timezone(timedelta(hours=tz_offset_hours)))


def classify_traffic_source(referrer_host: str | None, utm_source: str | None) -> str:
    """Sjednocená klasifikace zdroje návštěvy (Google / Seznam / Instagram / Facebook / Direct / Other)."""
    utm = (utm_source or "").strip().lower()
    ref = (referrer_host or "").strip().lower()

    if "instagram" in utm or "instagram.com" in ref or ref == "l.instagram.com":
        return "instagram"
    if "facebook" in utm or utm == "fb" or "facebook.com" in ref or "fb.com" in ref:
        return "facebook"
    if "google" in utm or "google." in ref:
        return "google"
    if "seznam" in utm or "seznam.cz" in ref:
        return "seznam"
    if not ref and not utm:
        return "direct"
    return "other"


def compute_snapshot_deltas(snapshots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Vypočte hodinové přírůstky (Δ likes, Δ comments, Δ shares, Δ saved, Δ reach, Δ views).

    Ošetřuje případné drobné záporné fluktuace (např. odliknutí) přes `max(0, curr - prev)`,
    aby heatmapy a křivky rychlosti růstu zůstaly čisté.
    """
    by_post: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for snap in snapshots:
        by_post[str(snap["post_id"])].append(snap)

    deltas: list[dict[str, Any]] = []
    for post_id, series in by_post.items():
        series_sorted = sorted(series, key=lambda r: parse_utc(r["captured_at"]))
        prev: dict[str, Any] | None = None
        for curr in series_sorted:
            if prev is None:
                # První snapshot po publikaci bere počáteční hodnoty jako první impuls, pokud je do 2 hodin po vydání
                d_likes = int(curr["likes_count"])
                d_comments = int(curr["comments_count"])
                d_shares = int(curr["shares_count"])
                d_saved = int(curr["saved_count"])
                d_reach = int(curr["reach_count"])
                d_views = int(curr["views_count"])
            else:
                d_likes = max(0, int(curr["likes_count"]) - int(prev["likes_count"]))
                d_comments = max(0, int(curr["comments_count"]) - int(prev["comments_count"]))
                d_shares = max(0, int(curr["shares_count"]) - int(prev["shares_count"]))
                d_saved = max(0, int(curr["saved_count"]) - int(prev["saved_count"]))
                d_reach = max(0, int(curr["reach_count"]) - int(prev["reach_count"]))
                d_views = max(0, int(curr["views_count"]) - int(prev["views_count"]))

            d_interactions = d_likes + d_comments + d_shares + d_saved
            deltas.append(
                {
                    "post_id": post_id,
                    "captured_at": str(curr["captured_at"]),
                    "delta_likes": d_likes,
                    "delta_comments": d_comments,
                    "delta_shares": d_shares,
                    "delta_saved": d_saved,
                    "delta_reach": d_reach,
                    "delta_views": d_views,
                    "delta_interactions": d_interactions,
                    "likes_count": int(curr["likes_count"]),
                    "comments_count": int(curr["comments_count"]),
                    "shares_count": int(curr["shares_count"]),
                    "saved_count": int(curr["saved_count"]),
                    "reach_count": int(curr["reach_count"]),
                    "views_count": int(curr["views_count"]),
                }
            )
            prev = curr

    return deltas


class AnalyticsAggregator:
    """Sestavuje kompletní JSON payload pro Dashboard Read API nad jakýmkoli DatabaseAdapterem."""

    def __init__(self, repo: AnalyticsRepository) -> None:
        self.repo = repo

    def build_dashboard_overview(
        self,
        project_id: str,
        *,
        days: int = 30,
        tz_offset_hours: int = 1,
    ) -> dict[str, Any]:
        project = self.repo.get_project(project_id)
        if not project:
            raise KeyError(f"Projekt '{project_id}' nebyl nalezen.")

        ref_dt = self.repo.get_latest_activity_timestamp(project_id)
        since_ts, since_date = self.repo.cutoff_iso(days, reference=ref_dt)
        prev_since_ts, prev_since_date = self.repo.cutoff_iso(days * 2, reference=ref_dt)

        web_events_all = self.repo.get_web_events(project_id, prev_since_ts)
        web_events = [e for e in web_events_all if str(e["occurred_at"]) >= since_ts]
        web_events_prev = [e for e in web_events_all if str(e["occurred_at"]) < since_ts]

        seo_rows_all = self.repo.get_seo_rows(project_id, prev_since_date)
        seo_rows = [r for r in seo_rows_all if str(r["metric_date"]) >= since_date]
        seo_rows_prev = [r for r in seo_rows_all if str(r["metric_date"]) < since_date]

        posts = self.repo.get_social_posts(project_id, since_utc=since_ts)
        snapshots = self.repo.get_social_snapshots_for_project(project_id, since_utc=since_ts)
        account_daily = self.repo.get_social_account_daily(project_id, since_date=since_date)

        deltas = compute_snapshot_deltas(snapshots)

        # --- 1. KPI souhrn ---
        total_visits = len(web_events)
        prev_visits = len(web_events_prev)
        ig_referrals = sum(
            1
            for e in web_events
            if classify_traffic_source(e.get("referrer_host"), e.get("utm_source")) == "instagram"
        )
        seo_clicks = sum(int(r["clicks"]) for r in seo_rows)
        prev_seo_clicks = sum(int(r["clicks"]) for r in seo_rows_prev)
        seo_impressions = sum(int(r["impressions"]) for r in seo_rows)
        avg_seo_ctr = round((seo_clicks / seo_impressions) * 100, 2) if seo_impressions else 0.0

        latest_snap_by_post: dict[str, dict[str, Any]] = {}
        for snap in snapshots:
            latest_snap_by_post[str(snap["post_id"])] = snap

        total_ig_views = sum(int(s["views_count"]) for s in latest_snap_by_post.values())
        total_ig_interactions = sum(
            int(s["likes_count"])
            + int(s["comments_count"])
            + int(s["shares_count"])
            + int(s["saved_count"])
            for s in latest_snap_by_post.values()
        )
        total_ig_saved = sum(int(s["saved_count"]) for s in latest_snap_by_post.values())

        ig_account_rows = [r for r in account_daily if r["platform"] == "instagram"]
        followers_now = int(ig_account_rows[-1]["followers_count"]) if ig_account_rows else 0
        followers_start = int(ig_account_rows[0]["followers_count"]) if ig_account_rows else followers_now
        followers_delta = followers_now - followers_start

        kpis = {
            "web_visits": total_visits,
            "web_visits_change_pct": _pct_change(total_visits, prev_visits),
            "ig_web_referrals": ig_referrals,
            "ig_web_share_pct": round((ig_referrals / total_visits) * 100, 1) if total_visits else 0.0,
            "seo_clicks": seo_clicks,
            "seo_clicks_change_pct": _pct_change(seo_clicks, prev_seo_clicks),
            "seo_impressions": seo_impressions,
            "seo_avg_ctr_pct": avg_seo_ctr,
            "ig_views": total_ig_views,
            "ig_interactions": total_ig_interactions,
            "ig_saved": total_ig_saved,
            "ig_followers": followers_now,
            "ig_followers_delta": followers_delta,
        }

        # --- 2. Denní vývoj návštěvnosti webu + IG přechodů ---
        daily_web = _aggregate_daily_web(web_events, tz_offset_hours)

        # --- 3. Zdroje návštěvnosti, zařízení a top stránky ---
        sources_breakdown = _aggregate_sources(web_events)
        devices_breakdown = _aggregate_devices(web_events)
        top_pages = _aggregate_top_pages(web_events)

        # --- 4. Heatmapy nejlepších časů (Den × Hodina) ---
        heatmaps = _build_heatmaps(web_events, deltas, tz_offset_hours)

        # --- 5. Seznam IG/social příspěvků s posledním snapshotem ---
        posts_summary = _build_posts_summary(posts, latest_snap_by_post)

        # --- 6. SEO přehled + automatické příležitosti (2. stránka Googlu) ---
        seo_section = _build_seo_section(seo_rows)

        # --- 7. Růst publika a srovnání typů obsahu (REELS vs CAROUSEL vs IMAGE) ---
        audience_section = {
            "daily": [
                {
                    "date": str(r["metric_date"]),
                    "platform": r["platform"],
                    "followers": int(r["followers_count"]),
                    "media_count": int(r["media_count"]),
                    "profile_views": int(r["profile_views"]),
                }
                for r in ig_account_rows
            ],
            "formats": _build_format_benchmarks(posts_summary),
        }

        return {
            "project": project,
            "range_days": days,
            "tz_offset_hours": tz_offset_hours,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "kpis": kpis,
            "daily_web": daily_web,
            "sources": sources_breakdown,
            "devices": devices_breakdown,
            "top_pages": top_pages,
            "heatmaps": heatmaps,
            "posts": posts_summary,
            "seo": seo_section,
            "audience": audience_section,
        }

    def build_post_lifecycle(
        self,
        post_id: str,
        *,
        tz_offset_hours: int = 1,
    ) -> dict[str, Any]:
        """Detailní křivka života příspěvku + hodinová korelace přechodů z Instagramu na web."""
        post = self.repo.get_social_post(post_id)
        if not post:
            raise KeyError(f"Příspěvek '{post_id}' nebyl nalezen.")

        snapshots = self.repo.get_snapshots_for_post(post_id)
        deltas = compute_snapshot_deltas(snapshots)

        pub_dt = parse_utc(post["published_at"])
        end_dt = parse_utc(snapshots[-1]["captured_at"]) if snapshots else pub_dt + timedelta(hours=48)
        # Přidáme okno +2 hodiny pro zachycení doběhu prokliků na web
        web_events = self.repo.get_web_events_between(
            str(post["project_id"]),
            pub_dt.strftime("%Y-%m-%d %H:%M:%S"),
            (end_dt + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
        )

        ig_web_by_hour: dict[int, int] = defaultdict(int)
        all_web_by_hour: dict[int, int] = defaultdict(int)
        for ev in web_events:
            ev_dt = parse_utc(ev["occurred_at"])
            hour_offset = int((ev_dt - pub_dt).total_seconds() // 3600)
            if hour_offset < 0:
                continue
            all_web_by_hour[hour_offset] += 1
            if classify_traffic_source(ev.get("referrer_host"), ev.get("utm_source")) == "instagram":
                ig_web_by_hour[hour_offset] += 1

        points: list[dict[str, Any]] = []
        total_correlated_ig_visits = 0
        for row in deltas:
            cap_dt = parse_utc(row["captured_at"])
            hour_since_pub = max(0, int(round((cap_dt - pub_dt).total_seconds() / 3600.0)))
            ig_visits = ig_web_by_hour.get(hour_since_pub, 0)
            total_correlated_ig_visits += ig_visits
            local_label = to_local_tz(cap_dt, tz_offset_hours).strftime("%d.%m. %H:%M")

            points.append(
                {
                    "hour_since_publish": hour_since_pub,
                    "captured_at": row["captured_at"],
                    "local_label": local_label,
                    "likes": row["likes_count"],
                    "comments": row["comments_count"],
                    "shares": row["shares_count"],
                    "saved": row["saved_count"],
                    "reach": row["reach_count"],
                    "views": row["views_count"],
                    "delta_likes": row["delta_likes"],
                    "delta_comments": row["delta_comments"],
                    "delta_views": row["delta_views"],
                    "delta_interactions": row["delta_interactions"],
                    "ig_web_visits": ig_visits,
                    "all_web_visits": all_web_by_hour.get(hour_since_pub, 0),
                }
            )

        return {
            "post": post,
            "correlated_ig_web_visits": total_correlated_ig_visits,
            "points": points,
        }


def _pct_change(current: int | float, previous: int | float) -> float | None:
    if previous <= 0:
        return None
    return round(((current - previous) / previous) * 100.0, 1)


def _aggregate_daily_web(web_events: list[dict[str, Any]], tz_offset_hours: int) -> list[dict[str, Any]]:
    by_day: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "instagram": 0, "google": 0, "seznam": 0, "facebook": 0, "direct": 0, "other": 0}
    )
    for ev in web_events:
        day_key = to_local_tz(parse_utc(ev["occurred_at"]), tz_offset_hours).strftime("%Y-%m-%d")
        src = classify_traffic_source(ev.get("referrer_host"), ev.get("utm_source"))
        by_day[day_key]["total"] += 1
        by_day[day_key][src] += 1

    return [{"date": day, **counts} for day, counts in sorted(by_day.items())]


def _aggregate_sources(web_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[str, int] = defaultdict(int)
    for ev in web_events:
        counts[classify_traffic_source(ev.get("referrer_host"), ev.get("utm_source"))] += 1
    total = sum(counts.values()) or 1
    return [
        {"source": src, "visits": cnt, "share_pct": round((cnt / total) * 100.0, 1)}
        for src, cnt in sorted(counts.items(), key=lambda item: item[1], reverse=True)
    ]


def _aggregate_devices(web_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[str, int] = defaultdict(int)
    for ev in web_events:
        dev = (ev.get("device_type") or "desktop").strip().lower()
        counts[dev] += 1
    total = sum(counts.values()) or 1
    return [
        {"device": dev, "visits": cnt, "share_pct": round((cnt / total) * 100.0, 1)}
        for dev, cnt in sorted(counts.items(), key=lambda item: item[1], reverse=True)
    ]


def _aggregate_top_pages(web_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"visits": 0, "ig_visits": 0})
    for ev in web_events:
        path = str(ev.get("path") or "/")
        counts[path]["visits"] += 1
        if classify_traffic_source(ev.get("referrer_host"), ev.get("utm_source")) == "instagram":
            counts[path]["ig_visits"] += 1
    ranked = sorted(counts.items(), key=lambda item: item[1]["visits"], reverse=True)[:10]
    return [{"path": path, **stats} for path, stats in ranked]


def _build_heatmaps(
    web_events: list[dict[str, Any]],
    deltas: list[dict[str, Any]],
    tz_offset_hours: int,
) -> dict[str, Any]:
    web_grid = [[0 for _ in range(24)] for _ in range(7)]
    ig_likes_grid = [[0 for _ in range(24)] for _ in range(7)]
    ig_views_grid = [[0 for _ in range(24)] for _ in range(7)]
    ig_interactions_grid = [[0 for _ in range(24)] for _ in range(7)]

    for ev in web_events:
        local_dt = to_local_tz(parse_utc(ev["occurred_at"]), tz_offset_hours)
        web_grid[local_dt.weekday()][local_dt.hour] += 1

    for d in deltas:
        local_dt = to_local_tz(parse_utc(d["captured_at"]), tz_offset_hours)
        dow, hr = local_dt.weekday(), local_dt.hour
        ig_likes_grid[dow][hr] += int(d["delta_likes"])
        ig_views_grid[dow][hr] += int(d["delta_views"])
        ig_interactions_grid[dow][hr] += int(d["delta_interactions"])

    def flatten(grid: list[list[int]]) -> list[list[int]]:
        # Formát [hour, day_of_week, value] přímo pro Apache ECharts heatmap
        return [[hr, dow, grid[dow][hr]] for dow in range(7) for hr in range(24)]

    def top_slots(grid: list[list[int]], limit: int = 3) -> list[dict[str, int]]:
        cells = [
            {"day_of_week": dow, "hour": hr, "value": grid[dow][hr]}
            for dow in range(7)
            for hr in range(24)
            if grid[dow][hr] > 0
        ]
        cells.sort(key=lambda c: c["value"], reverse=True)
        return cells[:limit]

    return {
        "web_visits": flatten(web_grid),
        "ig_delta_likes": flatten(ig_likes_grid),
        "ig_delta_views": flatten(ig_views_grid),
        "ig_delta_interactions": flatten(ig_interactions_grid),
        "best_web_slots": top_slots(web_grid),
        "best_ig_slots": top_slots(ig_interactions_grid),
    }


def _build_posts_summary(
    posts: list[dict[str, Any]],
    latest_snap_by_post: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for p in posts:
        snap = latest_snap_by_post.get(str(p["id"]))
        likes = int(snap["likes_count"]) if snap else 0
        comments = int(snap["comments_count"]) if snap else 0
        shares = int(snap["shares_count"]) if snap else 0
        saved = int(snap["saved_count"]) if snap else 0
        reach = int(snap["reach_count"]) if snap else 0
        views = int(snap["views_count"]) if snap else 0
        interactions = likes + comments + shares + saved
        engagement_rate = round((interactions / reach) * 100.0, 2) if reach > 0 else 0.0

        result.append(
            {
                "id": p["id"],
                "platform": p["platform"],
                "published_at": str(p["published_at"]),
                "title_excerpt": p["title_excerpt"] or "",
                "permalink": p["permalink"] or "",
                "media_type": p["media_type"] or "IMAGE",
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "saved": saved,
                "reach": reach,
                "views": views,
                "interactions": interactions,
                "engagement_rate_pct": engagement_rate,
            }
        )
    return result


def _build_seo_section(seo_rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_day: dict[str, dict[str, float]] = defaultdict(
        lambda: {"clicks": 0, "impressions": 0, "weighted_pos": 0.0}
    )
    by_query: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"clicks": 0, "impressions": 0, "weighted_pos": 0.0, "pages": defaultdict(int)}
    )

    for r in seo_rows:
        day = str(r["metric_date"])
        clicks = int(r["clicks"])
        impr = int(r["impressions"])
        pos = float(r["avg_position"])
        q = str(r["query"])
        page = str(r["page_url"])

        by_day[day]["clicks"] += clicks
        by_day[day]["impressions"] += impr
        by_day[day]["weighted_pos"] += pos * max(impr, 1)

        by_query[q]["clicks"] += clicks
        by_query[q]["impressions"] += impr
        by_query[q]["weighted_pos"] += pos * max(impr, 1)
        by_query[q]["pages"][page] += impr

    daily = []
    for day, agg in sorted(by_day.items()):
        impr = int(agg["impressions"])
        clicks = int(agg["clicks"])
        daily.append(
            {
                "date": day,
                "clicks": clicks,
                "impressions": impr,
                "ctr_pct": round((clicks / impr) * 100.0, 2) if impr else 0.0,
                "avg_position": round(agg["weighted_pos"] / max(impr, 1), 1),
            }
        )

    queries_list = []
    for q, agg in by_query.items():
        impr = int(agg["impressions"])
        clicks = int(agg["clicks"])
        avg_pos = round(agg["weighted_pos"] / max(impr, 1), 1)
        ctr_pct = round((clicks / impr) * 100.0, 2) if impr else 0.0
        top_page = max(agg["pages"].items(), key=lambda item: item[1])[0] if agg["pages"] else ""
        queries_list.append(
            {
                "query": q,
                "top_page": top_page,
                "clicks": clicks,
                "impressions": impr,
                "ctr_pct": ctr_pct,
                "avg_position": avg_pos,
            }
        )

    top_queries = sorted(queries_list, key=lambda x: (x["clicks"], x["impressions"]), reverse=True)[:15]

    # Automatická detekce "SEO příležitostí" (dotazy na 2. stránce Googlu: pozice 5.5–18 s vysokými zobrazeními)
    opportunities = []
    for item in queries_list:
        if 5.5 <= item["avg_position"] <= 18.0 and item["impressions"] >= 80:
            # Odhad přínosu při posunu do Top 3 (~8 % CTR)
            potential_clicks = max(0, int(round(item["impressions"] * 0.08)) - item["clicks"])
            opportunities.append({**item, "potential_extra_clicks": potential_clicks})
    opportunities.sort(key=lambda x: (x["potential_extra_clicks"], x["impressions"]), reverse=True)

    return {
        "daily": daily,
        "top_queries": top_queries,
        "opportunities": opportunities[:8],
    }


def _build_format_benchmarks(posts_summary: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in posts_summary:
        by_type[str(p["media_type"])].append(p)

    benchmarks = []
    for media_type, items in sorted(by_type.items()):
        count = len(items)
        benchmarks.append(
            {
                "media_type": media_type,
                "posts_count": count,
                "avg_likes": round(sum(i["likes"] for i in items) / count, 1),
                "avg_comments": round(sum(i["comments"] for i in items) / count, 1),
                "avg_saved": round(sum(i["saved"] for i in items) / count, 1),
                "avg_shares": round(sum(i["shares"] for i in items) / count, 1),
                "avg_views": round(sum(i["views"] for i in items) / count, 1),
                "avg_engagement_rate_pct": round(
                    sum(i["engagement_rate_pct"] for i in items) / count, 2
                ),
            }
        )
    benchmarks.sort(key=lambda b: b["avg_views"], reverse=True)
    return benchmarks
