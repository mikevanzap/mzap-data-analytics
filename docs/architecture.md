# Architektura MZAPDataAnalytics (0 Kč provoz, 100% automatika, bez cookies)

## 1. Přehled toku dat

```mermaid
flowchart LR
    Web["Weby (EdouardWeb, mzapdata.com...)"] -->|bez-cookie ping| Ingest["Ingest API (Azure Functions / CF Worker)"]
    GSC["Google Search Console API"] -->|denní sběr| Collector["Collector (Docker kontejner)"]
    IG["Instagram Graph API (Creator/Business)"] -->|hodinové snapshoty| Collector
    FB["Facebook Page Graph API (volitelně)"] -->|hodinové snapshoty| Collector
    Ingest --> DB[("Azure SQL Free (32 GB) / lokálně SQLite")]
    Collector --> DB
    DB --> Api["Dashboard Read API"]
    Api --> UI["Dashboard UI (React + ECharts, CZ/EN)"]
```

## 2. Bezplatná cloudová infrastruktura (Azure + GitHub)

### A) Kontejnerizovaný snapshotovací Collector — **0 Kč**
- **Azure Container Apps Jobs (Consumption plan):**
  - Permanentní měsíční free grant: **180 000 vCPU-sekund** a **360 000 GiB-sekund** na Azure předplatné.
  - Kontejner se spustí podle cron plánu (např. každou hodinu), stáhne nová data/snapshoty během ~10–20 sekund a okamžitě se vypne (**scale-to-zero**).
  - Odhadovaná spotřeba při běhu 1× za hodinu (0.25 vCPU × 15 s × 720 běhů) = **2 700 vCPU-s / měsíc (~1,5 % free grantu)**.
- **Registr pro Docker image:** **GitHub Container Registry (`ghcr.io`)** — build automaticky přes GitHub Actions.
- **Záložní varianta bez Azure:** Přímé spouštění téhož skriptu/kontejneru v **GitHub Actions** (`on.schedule`).

### B) Databáze — **0 Kč**
- **Azure SQL Database Free Offer (Serverless General Purpose):**
  - Permanentně zdarma (až 10 DB na předplatné): **100 000 vCore-sekund / měsíc** + **32 GB dat** + **32 GB záloh**.
  - **Důležité nastavení při vytváření:** Zvolit chování při vyčerpání limitu **`Auto-pause database until next month`** — tím máš 100% garanci faktury **0 Kč**.
- **Lokální vývoj:** Souborová **SQLite** databáze (`data/local/analytics.db`) se stejným datovým modelem.

### C) Dashboard hosting — **0 Kč**
- **Azure Static Web Apps (Free)** nebo **Cloudflare Pages (Free)** s přihlášením.

## 3. Plně automatický sběr ze sociálních sítí (Instagram + volitelně FB Page)

### Instagram Graph API (primární zdroj)
- **Předpoklad:** Instagram účet přepnutý na bezplatný **Professional účet** (*Creator* nebo *Business* — v aplikaci Instagram zdarma za 30 s).
- **Přístup pro vlastní účet:** Meta Developer App v *Development* režimu (bez nutnosti veřejného App Review).
- **Automaticky sbírané metriky:**
  - Příspěvky, karusely a Reels (`id`, `timestamp`, `media_type`, `caption`, `permalink`),
  - Angažovanost a dosah: `like_count`, `comments_count`, `shares`, `saved`, `reach`, `views` (aktuální sjednocená metrika zobrazení), `total_interactions`.
  - Statistiky účtu: počet sledujících (`followers_count`) a jejich denní vývoj.
- **Obnova tokenu:** Collector automaticky obnovuje long-lived token před uplynutím 60denní platnosti.

### Jak získat „kdy přibývají lajky a komentáře“ (Snapshot metoda)
Protože API neposkytuje čas každého jednotlivého lajku cizích uživatelů, collector u příspěvků mladších než 7 dní každou hodinu uloží nový řádek do `social_post_snapshots`:
- `Δ likes = snapshot(t) - snapshot(t-1)`
- `Δ comments = snapshot(t) - snapshot(t-1)`
- `Δ views = snapshot(t) - snapshot(t-1)`
- Agregací přes týdny vznikne přesná **heatmapa (den v týdnu × hodina)** pro optimální plánování budoucích příspěvků a vyhodnocení, jak rychle publikum reaguje.

## 4. SEO & Web analytika (bez cookies)

1. **Google Search Console API** (zdarma): denní snímky `query × page` (klíčová slova, pozice, prokliky, zobrazení, CTR) → detekce SEO příležitostí (dotazy na pozici 6–15 s vysokým počtem zobrazení).
2. **Vlastní bez-cookie Web Tracker**: zaznamenává 100% anonymní návštěvy (UTC čas, cesta stránky, referrer, UTM parametry z Instagram bio/Stories/FB, typ zařízení). **Nepoužívá žádné cookies**, neukládá osobní údaje ani IP adresy → žádná cookie lišta.
