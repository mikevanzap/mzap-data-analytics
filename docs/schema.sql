-- MZAPDataAnalytics — Základní multi-project datový model (100% automatický sběr, bez cookies)
-- Navrženo přenositelně (SQLite pro lokální vývoj / Azure SQL v cloudu)

-- 1. Registrované projekty (weby / značky)
CREATE TABLE IF NOT EXISTS projects (
    id              VARCHAR(64) PRIMARY KEY,      -- např. 'edouard-camians', 'mzapdata'
    name            VARCHAR(120) NOT NULL,        -- 'Edouard Camian''s'
    domain          VARCHAR(255) NOT NULL,        -- 'edouard-camians.com'
    default_lang    VARCHAR(10)  NOT NULL DEFAULT 'cs',
    gsc_site_url    VARCHAR(255),                 -- 'sc-domain:edouard-camians.com'
    ig_account_id   VARCHAR(128),                 -- Instagram Professional (Creator/Business) account ID
    fb_page_id      VARCHAR(128),                 -- volitelně ID Facebook Page
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Anonymní události návštěvnosti webu (bez cookies, bez IP a bez osobních údajů)
CREATE TABLE IF NOT EXISTS web_events (
    id              INTEGER PRIMARY KEY,
    project_id      VARCHAR(64)  NOT NULL,
    occurred_at     TIMESTAMP    NOT NULL,        -- UTC čas návštěvy
    path            VARCHAR(512) NOT NULL,        -- např. '/vystavy', '/o-eddiem'
    referrer_host   VARCHAR(255),                 -- např. 'l.instagram.com', 'google.com', 'seznam.cz'
    utm_source      VARCHAR(100),                 -- např. 'instagram', 'facebook'
    utm_medium      VARCHAR(100),                 -- např. 'bio', 'story', 'post'
    utm_campaign    VARCHAR(150),
    device_type     VARCHAR(32),                  -- 'mobile' | 'desktop' | 'tablet'
    country_code    VARCHAR(8),                   -- 'CZ', 'PL', 'SK'...
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 3. Denní SEO metriky z Google Search Console
CREATE TABLE IF NOT EXISTS seo_gsc_daily (
    project_id      VARCHAR(64)  NOT NULL,
    metric_date     DATE         NOT NULL,
    query           VARCHAR(512) NOT NULL,        -- vyhledávací dotaz v Googlu
    page_url        VARCHAR(512) NOT NULL,
    clicks          INTEGER      NOT NULL DEFAULT 0,
    impressions     INTEGER      NOT NULL DEFAULT 0,
    ctr             REAL         NOT NULL DEFAULT 0,
    avg_position    REAL         NOT NULL DEFAULT 0,
    PRIMARY KEY (project_id, metric_date, query, page_url),
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 4. Příspěvky na sociálních sítích (Instagram Graph API + volitelně Facebook Page API)
CREATE TABLE IF NOT EXISTS social_posts (
    id              VARCHAR(128) PRIMARY KEY,     -- IG media ID nebo FB post ID
    project_id      VARCHAR(64)  NOT NULL,
    platform        VARCHAR(32)  NOT NULL DEFAULT 'instagram', -- 'instagram' | 'facebook'
    published_at    TIMESTAMP    NOT NULL,        -- UTC čas zveřejnění
    title_excerpt   VARCHAR(300),                 -- začátek popisku (caption)
    permalink       VARCHAR(512),
    media_type      VARCHAR(32),                  -- 'IMAGE' | 'VIDEO' | 'REELS' | 'CAROUSEL_ALBUM'
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 5. Hodinové snapshoty příspěvků (pro křivky růstu lajků/komentářů a heatmapu nejlepších časů)
CREATE TABLE IF NOT EXISTS social_post_snapshots (
    id              INTEGER PRIMARY KEY,
    post_id         VARCHAR(128) NOT NULL,
    captured_at     TIMESTAMP    NOT NULL,        -- UTC čas pořízení snapshotu
    likes_count     INTEGER      NOT NULL DEFAULT 0,
    comments_count  INTEGER      NOT NULL DEFAULT 0,
    shares_count    INTEGER      NOT NULL DEFAULT 0,
    saved_count     INTEGER      NOT NULL DEFAULT 0, -- Instagram uložení (silný signál kvality)
    reach_count     INTEGER      NOT NULL DEFAULT 0,
    views_count     INTEGER      NOT NULL DEFAULT 0, -- Meta/IG sjednocená metrika 'views'
    FOREIGN KEY (post_id) REFERENCES social_posts(id)
);

-- 6. Denní snapshot profilu (vývoj počtu sledujících)
CREATE TABLE IF NOT EXISTS social_account_daily (
    project_id      VARCHAR(64)  NOT NULL,
    platform        VARCHAR(32)  NOT NULL DEFAULT 'instagram',
    metric_date     DATE         NOT NULL,
    followers_count INTEGER      NOT NULL DEFAULT 0,
    media_count     INTEGER      NOT NULL DEFAULT 0,
    profile_views   INTEGER      NOT NULL DEFAULT 0,
    PRIMARY KEY (project_id, platform, metric_date),
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- Výchozí pilotní záznam
INSERT INTO projects (id, name, domain, default_lang, gsc_site_url)
VALUES ('edouard-camians', 'Edouard Camian''s', 'edouard-camians.com', 'cs', 'sc-domain:edouard-camians.com');
