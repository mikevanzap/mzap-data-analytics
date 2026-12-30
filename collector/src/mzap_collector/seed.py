"""Deterministický generátor realistických testovacích dat pro okamžitý lokální vývoj.

Naplní lokální SQLite databázi realistickými 60denními daty pro:
1. `edouard-camians` (pilotní projekt — čeština, výstavy, Instagram Reels/Karusely/Fotky, GSC dotazy)
2. `mzapdata` (druhý projekt — ověření multi-project architektury od 1. dne)
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .db.repository import AnalyticsRepository


@dataclass
class SeedSummary:
    projects_seeded: int
    web_events: int
    seo_rows: int
    social_posts: int
    social_snapshots: int
    account_daily_rows: int


def seed_demo_data(
    repo: AnalyticsRepository,
    *,
    reset: bool = True,
    days: int = 60,
    seed_value: int = 202601,
    now_utc: datetime | None = None,
) -> SeedSummary:
    """Vygeneruje realistická, deterministická testovací data pro oba projekty."""
    rng = random.Random(seed_value)
    ref_now = (now_utc or datetime.now(timezone.utc)).replace(minute=0, second=0, microsecond=0)

    projects_spec = [
        {
            "id": "edouard-camians",
            "name": "Edouard Camian's",
            "domain": "edouard-camians.com",
            "default_lang": "cs",
            "gsc_site_url": "sc-domain:edouard-camians.com",
            "ig_account_id": "17841400000000001",
            "fb_page_id": None,
            "base_daily_visits": 52,
            "base_followers": 1180,
            "pages": [
                ("/", 0.31),
                ("/vystavy", 0.22),
                ("/o-eddiem", 0.18),
                ("/galerie", 0.14),
                ("/rodokmen", 0.09),
                ("/kontakt", 0.06),
            ],
            "seo_queries": [
                # (query, page_url, base_impr_day, base_pos, base_ctr)
                ("edouard camian's", "https://edouard-camians.com/", 28, 1.3, 0.38),
                ("edouard camians vystavy", "https://edouard-camians.com/vystavy", 14, 1.8, 0.29),
                ("kralovsky pudl vystava brno", "https://edouard-camians.com/vystavy", 36, 7.4, 0.031),
                ("chovatelska stanice pudl cr", "https://edouard-camians.com/o-eddiem", 44, 9.2, 0.022),
                ("vystavni strih pudl pece", "https://edouard-camians.com/galerie", 52, 11.4, 0.017),
                ("mezinarodni vystava psu vysledky", "https://edouard-camians.com/vystavy", 39, 8.6, 0.025),
                ("velky pudl povaha a vychova", "https://edouard-camians.com/o-eddiem", 48, 12.8, 0.014),
                ("eddie pudl instagram", "https://edouard-camians.com/galerie", 18, 2.4, 0.24),
                ("standard poodle show czech", "https://edouard-camians.com/vystavy", 25, 6.8, 0.038),
                ("rodokmen velky pudl fci", "https://edouard-camians.com/rodokmen", 29, 10.1, 0.019),
            ],
            "posts": [
                ("REELS", "Ranní trénink před mezinárodní výstavou v Brně! Jak se vám líbí pohyb v kruhu?"),
                ("CAROUSEL_ALBUM", "5 tipů na péči o srst před výstavním víkendem — krok za krokem v galerii"),
                ("IMAGE", "Zlatá hodinka po procházce. Eddie a jeho typický pohled po tréninku"),
                ("REELS", "Zákulisí přípravy na MVP Praha: od koupání až po první krok na koberec"),
                ("CAROUSEL_ALBUM", "Výsledky z víkendové výstavy + nové fotky na edouard-camians.com/vystavy"),
                ("IMAGE", "Nedělní pohoda a plánování další výstavní sezóny"),
                ("REELS", "Zpomalený záběr ze závěrečných soutěží — ten pocit, když to vyjde!"),
                ("CAROUSEL_ALBUM", "Proměna za poslední rok: od dorostu po šampiona"),
                ("IMAGE", "Nový článek na webu o rodokmenu a historii linie (odkaz v bio)"),
                ("REELS", "30 sekund čisté radosti na louce po návratu z výstavy"),
            ],
        },
        {
            "id": "mzapdata",
            "name": "MZAPData",
            "domain": "mzapdata.com",
            "default_lang": "en",
            "gsc_site_url": "sc-domain:mzapdata.com",
            "ig_account_id": "17841400000000002",
            "fb_page_id": None,
            "base_daily_visits": 38,
            "base_followers": 640,
            "pages": [
                ("/", 0.34),
                ("/projects", 0.24),
                ("/weather", 0.19),
                ("/garden", 0.13),
                ("/analytics", 0.10),
            ],
            "seo_queries": [
                ("mzapdata", "https://mzapdata.com/", 16, 1.2, 0.42),
                ("cookieless web analytics azure free", "https://mzapdata.com/analytics", 34, 8.1, 0.029),
                ("diy home weather station dashboard", "https://mzapdata.com/weather", 46, 9.8, 0.021),
                ("smart garden sensor telemetry", "https://mzapdata.com/garden", 31, 11.2, 0.018),
                ("instagram graph api hourly snapshots", "https://mzapdata.com/analytics", 28, 6.4, 0.041),
                ("azure sql free tier serverless analytics", "https://mzapdata.com/projects", 41, 13.5, 0.013),
                ("zero cost personal data platform", "https://mzapdata.com/projects", 22, 4.1, 0.085),
            ],
            "posts": [
                ("CAROUSEL_ALBUM", "How we built a 0 CZK cookieless analytics stack on Azure SQL Free + ECharts"),
                ("REELS", "Live weather station telemetry update — wind & solar curves in real time"),
                ("IMAGE", "New smart garden soil moisture dashboard is live on garden.mzapdata.com"),
                ("REELS", "Hourly Instagram snapshot heatmaps: finding the exact peak hour for posts"),
                ("CAROUSEL_ALBUM", "Architecture breakdown: Container Apps Jobs scale-to-zero vs cron"),
                ("IMAGE", "Weekend build log: multi-project dashboard in React, TypeScript & ECharts"),
            ],
        },
    ]

    total_web = 0
    total_seo = 0
    total_posts = 0
    total_snaps = 0
    total_acct = 0

    for spec in projects_spec:
        pid = spec["id"]
        repo.upsert_project(
            project_id=pid,
            name=spec["name"],
            domain=spec["domain"],
            default_lang=spec["default_lang"],
            gsc_site_url=spec["gsc_site_url"],
            ig_account_id=spec["ig_account_id"],
            fb_page_id=spec["fb_page_id"],
        )
        if reset:
            repo.clear_project_data(pid)

        web_rows: list[tuple[Any, ...]] = []
        seo_rows: list[tuple[Any, ...]] = []
        post_rows: list[tuple[Any, ...]] = []
        snap_rows: list[tuple[Any, ...]] = []
        acct_rows: list[tuple[Any, ...]] = []

        # 1. Generování příspěvků a hodinových snapshotů
        posts_data = spec["posts"]
        post_pub_times: list[tuple[datetime, str, str]] = []
        step_days = max(2, int(26 / max(len(posts_data), 1)))
        for idx, (media_type, caption) in enumerate(posts_data):
            days_ago = max(1, (len(posts_data) - 1 - idx) * step_days + rng.randint(0, 1))
            # Preferujeme večerní a pozdně odpolední publikaci (16–20 CET = 15–19 UTC)
            pub_hour_utc = rng.choice([10, 15, 16, 17, 18, 19])
            pub_dt = (ref_now - timedelta(days=days_ago)).replace(hour=pub_hour_utc, minute=0, second=0)
            post_id = f"ig_{pid.replace('-', '_')}_{idx + 1:03d}"
            permalink = f"https://instagram.com/p/{post_id}/"
            post_rows.append((post_id, pid, "instagram", _fmt_utc(pub_dt), caption, permalink, media_type))
            post_pub_times.append((pub_dt, media_type, post_id))

            # Rozdílný výkon formátů: REELS > CAROUSEL_ALBUM > IMAGE
            scale = {"REELS": 1.65, "CAROUSEL_ALBUM": 1.18, "IMAGE": 0.82}.get(media_type, 1.0)
            quality_factor = rng.uniform(0.85, 1.35) * scale

            likes = comments = shares = saved = reach = views = 0
            # Hodinové snapshoty po dobu 72 hodin (nebo do `ref_now`)
            max_hours = min(72, max(12, int((ref_now - pub_dt).total_seconds() // 3600)))
            for h in range(1, max_hours + 1):
                cap_dt = pub_dt + timedelta(hours=h)
                if cap_dt > ref_now:
                    break
                cet_hour = (cap_dt.hour + 1) % 24
                cet_dow = (cap_dt + timedelta(hours=1)).weekday()

                # Přirozená křivka zapojení: silný start prvních 5 hodin + večerní a víkendový boost
                decay = math.exp(-h / 14.0) + 0.14 * math.exp(-((h - 24) ** 2) / 30.0)
                tod_boost = _hourly_activity_multiplier(cet_dow, cet_hour)
                intensity = quality_factor * decay * tod_boost

                d_likes = max(0, int(round(rng.uniform(8, 22) * intensity)))
                d_comments = max(0, int(round(rng.uniform(0.4, 2.2) * intensity)))
                d_saved = max(
                    0,
                    int(
                        round(
                            rng.uniform(1.5, 5.0)
                            * intensity
                            * (1.35 if media_type == "CAROUSEL_ALBUM" else 1.0)
                        )
                    ),
                )
                d_shares = max(
                    0,
                    int(
                        round(
                            rng.uniform(0.8, 3.8)
                            * intensity
                            * (1.45 if media_type == "REELS" else 0.9)
                        )
                    ),
                )
                d_views = max(d_likes * 4, int(round(rng.uniform(90, 260) * intensity)))
                d_reach = max(int(d_views * rng.uniform(0.62, 0.78)), d_likes * 3)

                likes += d_likes
                comments += d_comments
                shares += d_shares
                saved += d_saved
                reach += d_reach
                views += d_views

                snap_rows.append(
                    (post_id, _fmt_utc(cap_dt), likes, comments, shares, saved, reach, views)
                )

                # Korelované prokliky z Instagramu na web v prvních 24 hodinách po vydání
                if h <= 24:
                    ig_click_burst = int(round(rng.uniform(0.8, 3.4) * intensity))
                    for _ in range(ig_click_burst):
                        ev_dt = cap_dt - timedelta(minutes=rng.randint(1, 55))
                        target_path = _weighted_choice(rng, spec["pages"])
                        web_rows.append(
                            (
                                pid,
                                _fmt_utc(ev_dt),
                                target_path,
                                "l.instagram.com",
                                "instagram",
                                "reel" if media_type == "REELS" else "bio",
                                post_id,
                                _weighted_choice(rng, [("mobile", 0.86), ("desktop", 0.11), ("tablet", 0.03)]),
                                _weighted_choice(rng, [("CZ", 0.74), ("SK", 0.12), ("PL", 0.06), ("DE", 0.05), ("US", 0.03)]),
                            )
                        )

        # 2. Organické a přímé návštěvy webu za `days` dní (s realistickou denní/hodinovou křivkou)
        for day_offset in range(days, -1, -1):
            day_base = (ref_now - timedelta(days=day_offset)).replace(hour=0, minute=0, second=0)
            # Mírný rostoucí trend návštěvnosti v čase
            trend = 0.82 + 0.36 * ((days - day_offset) / max(days, 1))
            weekend_factor = 1.22 if day_base.weekday() in (5, 6) else 1.0
            day_visits = max(12, int(round(spec["base_daily_visits"] * trend * weekend_factor * rng.uniform(0.82, 1.20))))

            for _ in range(day_visits):
                cet_hour = _sample_cet_hour(rng, day_base.weekday())
                ev_dt = day_base + timedelta(hours=cet_hour - 1, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
                if ev_dt > ref_now:
                    continue

                source_pick = _weighted_choice(
                    rng,
                    [
                        ("google", 0.34),
                        ("instagram", 0.24),
                        ("seznam", 0.16 if spec["default_lang"] == "cs" else 0.03),
                        ("direct", 0.16 if spec["default_lang"] == "cs" else 0.29),
                        ("facebook", 0.07),
                        ("other", 0.03),
                    ],
                )
                ref_host, utm_src, utm_med = _source_metadata(source_pick, rng)
                device = _weighted_choice(
                    rng,
                    [("mobile", 0.68), ("desktop", 0.27), ("tablet", 0.05)]
                    if source_pick != "instagram"
                    else [("mobile", 0.88), ("desktop", 0.09), ("tablet", 0.03)],
                )
                country = _weighted_choice(
                    rng,
                    [("CZ", 0.72), ("SK", 0.13), ("PL", 0.06), ("DE", 0.05), ("GB", 0.04)]
                    if spec["default_lang"] == "cs"
                    else [("US", 0.36), ("CZ", 0.28), ("DE", 0.16), ("GB", 0.12), ("NL", 0.08)],
                )
                web_rows.append(
                    (
                        pid,
                        _fmt_utc(ev_dt),
                        _weighted_choice(rng, spec["pages"]),
                        ref_host,
                        utm_src,
                        utm_med,
                        None,
                        device,
                        country,
                    )
                )

            # 3. Denní SEO metriky (Google Search Console)
            metric_date = day_base.strftime("%Y-%m-%d")
            for query_text, page_url, base_impr, base_pos, base_ctr in spec["seo_queries"]:
                impressions = max(3, int(round(base_impr * trend * rng.uniform(0.75, 1.30))))
                pos = round(max(1.0, base_pos - 0.5 * ((days - day_offset) / max(days, 1)) + rng.uniform(-0.6, 0.6)), 2)
                ctr = max(0.005, min(0.65, base_ctr * rng.uniform(0.8, 1.25)))
                clicks = min(impressions, int(round(impressions * ctr)))
                actual_ctr = round(clicks / impressions, 6) if impressions else 0.0
                seo_rows.append((pid, metric_date, query_text, page_url, clicks, impressions, actual_ctr, pos))

            # 4. Denní snapshot profilu (vývoj sledujících)
            followers = int(spec["base_followers"] + (days - day_offset) * rng.uniform(1.8, 3.1))
            media_cnt = 42 + int((days - day_offset) / 4)
            prof_views = int(round(rng.uniform(35, 95) * trend * weekend_factor))
            acct_rows.append((pid, "instagram", metric_date, followers, media_cnt, prof_views))

        repo.upsert_social_posts(post_rows)
        repo.insert_social_snapshots_bulk(snap_rows)
        repo.insert_web_events_bulk(web_rows)
        repo.upsert_seo_gsc_daily(seo_rows)
        repo.upsert_social_account_daily(acct_rows)

        total_posts += len(post_rows)
        total_snaps += len(snap_rows)
        total_web += len(web_rows)
        total_seo += len(seo_rows)
        total_acct += len(acct_rows)

    return SeedSummary(
        projects_seeded=len(projects_spec),
        web_events=total_web,
        seo_rows=total_seo,
        social_posts=total_posts,
        social_snapshots=total_snaps,
        account_daily_rows=total_acct,
    )


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _weighted_choice(rng: random.Random, options: list[tuple[str, float]]) -> str:
    total = sum(w for _, w in options)
    pick = rng.uniform(0, total)
    acc = 0.0
    for val, weight in options:
        acc += weight
        if pick <= acc:
            return val
    return options[-1][0]


def _hourly_activity_multiplier(dow: int, cet_hour: int) -> float:
    # Večerní špička 18–21 CET + víkendové dopoledne 9–11 CET
    hour_weights = [
        0.18, 0.10, 0.08, 0.07, 0.08, 0.15,
        0.35, 0.62, 0.85, 1.05, 1.12, 1.02,
        1.15, 0.98, 0.92, 1.00, 1.18, 1.38,
        1.68, 1.92, 1.85, 1.48, 0.88, 0.42,
    ]
    dow_boost = {0: 0.92, 1: 0.96, 2: 1.08, 3: 1.15, 4: 1.12, 5: 1.24, 6: 1.30}[dow]
    extra = 1.25 if (dow in (5, 6) and 9 <= cet_hour <= 11) else 1.0
    return hour_weights[cet_hour] * dow_boost * extra


def _sample_cet_hour(rng: random.Random, dow: int) -> int:
    weights = [_hourly_activity_multiplier(dow, h) for h in range(24)]
    total = sum(weights)
    pick = rng.uniform(0, total)
    acc = 0.0
    for h, w in enumerate(weights):
        acc += w
        if pick <= acc:
            return h
    return 19


def _source_metadata(source: str, rng: random.Random) -> tuple[str | None, str | None, str | None]:
    if source == "google":
        return ("www.google.com", None, None)
    if source == "seznam":
        return ("search.seznam.cz", None, None)
    if source == "instagram":
        med = rng.choice(["bio", "story", "reel"])
        return ("l.instagram.com", "instagram", med)
    if source == "facebook":
        return ("l.facebook.com", "facebook", "post")
    if source == "direct":
        return (None, None, None)
    return ("reddit.com", None, None)
