# MZAPDataAnalytics — Multi-Project Web, SEO & Social Analytics Platform

Tento projekt je součást ekosystému **MZAP** (`mzapdata.com`), navržený pro **100% automatický** sběr, hodinové snapshotování a vizualizaci statistik z webů a sociálních sítí s **nulovými provozními náklady (0 Kč)** a **bez cookies**.

## Kontext a cíl projektu

- **První pilotní sledovaný projekt:** `Edouard Camian's` (`edouard-camians.com`, zdrojový kód v `..\EdouardWeb\`) + propojený **Instagram** (případně později i Facebook Page).
- **Multi-project design od 1. dne:** Všechny tabulky, konektory i dashboard jsou parametrizované přes `project_id`, takže později jedním záznamem v konfiguraci přibudou další weby (`mzapdata.com`, `weather.mzapdata.com`, `garden.mzapdata.com` či další účty).
- **Zásada „100% automatika, nula cookies“:**
  - **Žádné ruční přepisování ani manuální importy** — veškerá data tečou automaticky přes oficiální API a lehký bez-cookie web tracker.
  - **Žádné cookies ani cookie lišty** — tracker neukládá cookies ani osobní údaje (GDPR friendly bez otravných bannerů).
- **Hlavní analytické otázky:**
  1. Kdy lidé nejčastěji navštěvují web a odkud přicházejí (Google / Seznam / Instagram / Facebook / přímo)?
  2. Na jaká klíčová slova a pozice web získává návštěvnost z Googlu (**Google Search Console API**) a co konkrétně zlepšit pro SEO?
  3. Jak si vedou příspěvky / Reels na **Instagramu** v čase (hodinové snapshoty `like_count`, `comments_count`, `shares`, `saved`, `reach`, `views`) → **heatmapa nejlepších dnů a hodin pro publikaci** + korelace sociální sítě → návštěvnost webu.
- **Lokalizace:** Plná podpora **češtiny (výchozí pro pilot)** a **angličtiny** (`i18n` v dashboardu).

## Důležité technické principy API

1. **Instagram Graph API (primární social zdroj):**
   - Vyžaduje bezplatný **Instagram Professional účet** (*Creator* nebo *Business* — přepnutí v nastavení aplikace Instagram zdarma za 30 s).
   - Pro vlastní účty stačí Meta Developer App v *Development* režimu (bez zdlouhavého App Review).
   - Podporuje jak **Instagram Login** (samostatný IG účet), tak **Meta Graph API** (IG + případná Facebook Page společně).
   - Používat aktuální metriky (`views`, `reach`, `saved`, `shares`, `total_interactions`, `like_count`, `comments_count`) — **nepoužívat** zrušené legacy metriky `impressions` / `plays`.
2. **Hodinové snapshotování pro časovou křivku lajků a komentářů:**
   - API neposkytuje časové razítko každého jednotlivého lajku cizího uživatele.
   - Řešení: **Kontejnerizovaný snapshotovací collector** běží každou hodinu (u čerstvých příspěvků do 7 dnů) a ukládá časové řady `social_post_snapshots` → z diferencí (`Δ likes`, `Δ comments`, `Δ views`) vznikne přesná křivka aktivity i heatmapa nejlepších časů publikace.
3. **Web Tracker bez cookies + Google Search Console API:**
   - Web tracker je ~2 KB skript bez cookies a bez ukládání IP adres (zaznamenává čas v UTC, cestu URL, referrer, UTM parametry a typ zařízení).
   - Google Search Console API denně stahuje reálné vyhledávací dotazy, pozice, prokliky a CTR.

## Cílová 0 Kč architektura (Azure + GitHub)

| Vrstva | Doporučená technologie (0 Kč) | Alternativa |
| :--- | :--- | :--- |
| **Collector (kontejner)** | Docker image (`ghcr.io`) spouštěný jako **Azure Container Apps Job** (cron, permanentní free grant: 180 000 vCPU-s + 360 000 GiB-s / měsíc, scale-to-zero) | **GitHub Actions** (`schedule: cron`) |
| **Databáze** | **Azure SQL Database Free Offer** (permanentně zdarma: 100 000 vCore-s/měsíc + 32 GB, nastavit auto-pause při limitu = 0 Kč garance) | Lokálně **SQLite**, v cloudu též Supabase / Cloudflare D1 |
| **Web Tracker** | Lehký bez-cookie JS skript (`tracker/`) + malý ingest endpoint (Azure Functions / Cloudflare Worker / PHP) | — |
| **SEO Data** | **Google Search Console API** (zdarma, OAuth / Service Account) | — |
| **Social Data** | **Instagram Graph API** (Professional Creator/Business) + volitelně **Facebook Page Graph API** | — |
| **Dashboard UI** | **React + TypeScript + Vite + ECharts** (CZ/EN i18n), hosting na **Azure Static Web Apps** nebo **Cloudflare Pages** | — |
| **Zabezpečení dashboardu** | Přihlášení (Cloudflare Access / Azure SWA Auth / token), žádné API klíče ani tokeny v prohlížeči | — |

## Pravidla pro agenta v tomto projektu

1. **Bezpečnost a tajné údaje:** Nikdy necommitovat OAuth tokeny, Instagram/Meta Access Tokeny, Google Service Account JSON klíče, connection stringy do Azure SQL ani `.env` soubory. Vždy poskytovat `.env.example`.
2. **Automatická obnova tokenů:** Počítat s tím, že long-lived Instagram/Meta tokeny mají platnost ~60 dní → collector má obsahovat automatický refresh před expirací a notifikaci při chybě.
3. **Lokální vývoj bez nutnosti cloudu:** Collector i dashboard musí jít spustit a otestovat lokálně (proti lokální SQLite DB s realistickými testovacími daty), než se připojí ostré Azure SQL a API klíče.
4. **Abstrakce databáze:** Udržovat SQL dotazy čisté a oddělené v datové vrstvě (SQLite lokálně ↔ Azure SQL v produkci).
5. **Konzistence s ekosystémem MZAP:** Při publikaci na GitHub založit samostatné repo (`mikevanzap/mzap-data-analytics`) a aktualizovat přehled v `..\AGENTS.md`.
