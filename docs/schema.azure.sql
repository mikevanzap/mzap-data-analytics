-- MZAPDataAnalytics — Produkční T-SQL schéma pro Azure SQL Database Free Offer
-- (Serverless General Purpose: 100 000 vCore-s/měsíc + 32 GB, nastavit Auto-pause při limitu = 0 Kč)
-- Plně kompatibilní s přenositelným datovým modelem v docs/schema.sql.

-- 1. Registrované projekty (weby / značky)
IF OBJECT_ID(N'dbo.projects', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.projects (
        id              NVARCHAR(64)  NOT NULL CONSTRAINT PK_projects PRIMARY KEY,
        name            NVARCHAR(120) NOT NULL,
        domain          NVARCHAR(255) NOT NULL,
        default_lang    NVARCHAR(10)  NOT NULL CONSTRAINT DF_projects_lang DEFAULT N'cs',
        gsc_site_url    NVARCHAR(255) NULL,
        ig_account_id   NVARCHAR(128) NULL,
        fb_page_id      NVARCHAR(128) NULL,
        created_at      DATETIME2(0)  NOT NULL CONSTRAINT DF_projects_created DEFAULT SYSUTCDATETIME()
    );
END;

-- 2. Anonymní události návštěvnosti webu (bez cookies, bez IP a bez osobních údajů)
IF OBJECT_ID(N'dbo.web_events', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.web_events (
        id              BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_web_events PRIMARY KEY,
        project_id      NVARCHAR(64)  NOT NULL,
        occurred_at     DATETIME2(0)  NOT NULL,
        path            NVARCHAR(512) NOT NULL,
        referrer_host   NVARCHAR(255) NULL,
        utm_source      NVARCHAR(100) NULL,
        utm_medium      NVARCHAR(100) NULL,
        utm_campaign    NVARCHAR(150) NULL,
        device_type     NVARCHAR(32)  NULL,
        country_code    NVARCHAR(8)   NULL,
        CONSTRAINT FK_web_events_project FOREIGN KEY (project_id) REFERENCES dbo.projects(id)
    );

    CREATE INDEX IX_web_events_project_time
        ON dbo.web_events (project_id, occurred_at DESC)
        INCLUDE (path, referrer_host, utm_source, device_type);
END;

-- 3. Denní SEO metriky z Google Search Console
IF OBJECT_ID(N'dbo.seo_gsc_daily', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.seo_gsc_daily (
        project_id      NVARCHAR(64)  NOT NULL,
        metric_date     DATE          NOT NULL,
        query           NVARCHAR(400) NOT NULL,
        page_url        NVARCHAR(400) NOT NULL,
        clicks          INT           NOT NULL CONSTRAINT DF_seo_clicks DEFAULT 0,
        impressions     INT           NOT NULL CONSTRAINT DF_seo_impressions DEFAULT 0,
        ctr             FLOAT         NOT NULL CONSTRAINT DF_seo_ctr DEFAULT 0,
        avg_position    FLOAT         NOT NULL CONSTRAINT DF_seo_pos DEFAULT 0,
        CONSTRAINT PK_seo_gsc_daily PRIMARY KEY (project_id, metric_date, query, page_url),
        CONSTRAINT FK_seo_gsc_project FOREIGN KEY (project_id) REFERENCES dbo.projects(id)
    );

    CREATE INDEX IX_seo_gsc_project_date
        ON dbo.seo_gsc_daily (project_id, metric_date DESC)
        INCLUDE (clicks, impressions, ctr, avg_position);
END;

-- 4. Příspěvky na sociálních sítích (Instagram Graph API + volitelně Facebook Page API)
IF OBJECT_ID(N'dbo.social_posts', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.social_posts (
        id              NVARCHAR(128) NOT NULL CONSTRAINT PK_social_posts PRIMARY KEY,
        project_id      NVARCHAR(64)  NOT NULL,
        platform        NVARCHAR(32)  NOT NULL CONSTRAINT DF_social_posts_platform DEFAULT N'instagram',
        published_at    DATETIME2(0)  NOT NULL,
        title_excerpt   NVARCHAR(300) NULL,
        permalink       NVARCHAR(512) NULL,
        media_type      NVARCHAR(32)  NULL,
        CONSTRAINT FK_social_posts_project FOREIGN KEY (project_id) REFERENCES dbo.projects(id)
    );

    CREATE INDEX IX_social_posts_project_pub
        ON dbo.social_posts (project_id, published_at DESC);
END;

-- 5. Hodinové snapshoty příspěvků (pro křivky růstu lajků/komentářů a heatmapu nejlepších časů)
IF OBJECT_ID(N'dbo.social_post_snapshots', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.social_post_snapshots (
        id              BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_social_post_snapshots PRIMARY KEY,
        post_id         NVARCHAR(128) NOT NULL,
        captured_at     DATETIME2(0)  NOT NULL,
        likes_count     INT           NOT NULL CONSTRAINT DF_snap_likes DEFAULT 0,
        comments_count  INT           NOT NULL CONSTRAINT DF_snap_comments DEFAULT 0,
        shares_count    INT           NOT NULL CONSTRAINT DF_snap_shares DEFAULT 0,
        saved_count     INT           NOT NULL CONSTRAINT DF_snap_saved DEFAULT 0,
        reach_count     INT           NOT NULL CONSTRAINT DF_snap_reach DEFAULT 0,
        views_count     INT           NOT NULL CONSTRAINT DF_snap_views DEFAULT 0,
        CONSTRAINT FK_social_post_snapshots_post FOREIGN KEY (post_id) REFERENCES dbo.social_posts(id)
    );

    CREATE INDEX IX_social_post_snapshots_post_time
        ON dbo.social_post_snapshots (post_id, captured_at ASC);
END;

-- 6. Denní snapshot profilu (vývoj počtu sledujících)
IF OBJECT_ID(N'dbo.social_account_daily', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.social_account_daily (
        project_id      NVARCHAR(64) NOT NULL,
        platform        NVARCHAR(32) NOT NULL CONSTRAINT DF_social_acct_platform DEFAULT N'instagram',
        metric_date     DATE         NOT NULL,
        followers_count INT          NOT NULL CONSTRAINT DF_acct_followers DEFAULT 0,
        media_count     INT          NOT NULL CONSTRAINT DF_acct_media DEFAULT 0,
        profile_views   INT          NOT NULL CONSTRAINT DF_acct_views DEFAULT 0,
        CONSTRAINT PK_social_account_daily PRIMARY KEY (project_id, platform, metric_date),
        CONSTRAINT FK_social_account_daily_project FOREIGN KEY (project_id) REFERENCES dbo.projects(id)
    );
END;

-- Výchozí pilotní záznam (idempotentní)
IF NOT EXISTS (SELECT 1 FROM dbo.projects WHERE id = N'edouard-camians')
BEGIN
    INSERT INTO dbo.projects (id, name, domain, default_lang, gsc_site_url)
    VALUES (N'edouard-camians', N'Edouard Camian''s', N'edouard-camians.com', N'cs', N'sc-domain:edouard-camians.com');
END;
