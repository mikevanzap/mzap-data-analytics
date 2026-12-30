# Nasazení MZAPDataAnalytics na `analytics.mzapdata.com` (garance 0 Kč provozu)

Tento návod propojuje **GitHub + Azure Free Tier + WEDOS DNS + Google Search Console + Instagram Graph API** bez nutnosti mít lokálně nainstalovaný Docker.

## Přehled výsledné 0 Kč architektury

| Komponenta | Adresa / Služba | Free limit (permanentně 0 Kč) |
| :--- | :--- | :--- |
| **Dashboard UI + Tracker JS** | `https://analytics.mzapdata.com` (**Azure Static Web Apps Free**) | 100 GB přenosu/měsíc + vlastní doména + HTTPS certifikát |
| **Read API + Ingest `/api/collect`** | **Azure Container App** (min-replicas = `0`, scale-to-zero) | 180 000 vCPU-s + 360 000 GiB-s + 2 mil. HTTP requestů/měsíc |
| **Hodinový Collector (Cron)** | **Azure Container Apps Job** (`0 * * * *`) | Sdílí stejný 180 000 vCPU-s free grant (spotřeba ~1,5 %) |
| **Databáze** | **Azure SQL Database Free Offer** | 100 000 vCore-s/měsíc + 32 GB (**Auto-pause = garance 0 Kč**) |
| **Docker image registr** | **GitHub Container Registry (`ghcr.io`)** | Zdarma přes GitHub Actions |

---

## Krok 1 — Publikace na GitHub (`mikevanzap/mzap-data-analytics`)

1. Založ repozitář `mikevanzap/mzap-data-analytics` a pushni větev `main`.
2. GitHub Actions automaticky spustí:
   - `.github/workflows/ci.yml` (Python testy + TypeScript/Vite build)
   - `.github/workflows/publish-collector.yml` (sestaví a nahraje Docker image `ghcr.io/mikevanzap/mzap-data-analytics-collector:latest`).
3. V GitHub → Packages zkontroluj viditelnost balíčku `mzap-data-analytics-collector` (pokud je privátní, v Azure Container Apps přidáš GitHub PAT s `read:packages`, nebo ho pro portfolio necháš veřejný — neobsahuje žádné tajné údaje!).

---

## Krok 2 — Azure SQL Database Free Offer (0 Kč garance)

1. V **Azure Portal** vytvoř Resource Group např. `rg-mzap-analytics` (region **West Europe** nebo **Germany West Central**).
2. Vytvoř **SQL Database** → hned nahoře klikni na banner **Apply offer (Try Azure SQL Database for free)**.
3. **Klíčové nastavení proti nechtěné faktuře:**
   - U volby chování po vyčerpání měsíčního free limitu vyber **`Auto-pause database until next month`**!
4. V záložce **Networking** povol:
   - `Allow Azure services and resources to access this server` = **Yes**
   - *(pro první test z PC můžeš přidat i svou aktuální IP adresu)*.
5. Zkopíruj **ODBC connection string** (`Driver={ODBC Driver 18 for SQL Server};...`) a ulož si ho bezpečně (nikdy ne do gitu!).

---

## Krok 3 — Azure Container Apps (API + Hodinový Collector ze stejného Docker image)

1. V `rg-mzap-analytics` vytvoř **Container App** (např. `ca-mzap-analytics-api`):
   - **Image:** `ghcr.io/mikevanzap/mzap-data-analytics-collector:latest`
   - **Command override:** `python -m mzap_collector.cli serve --host 0.0.0.0 --port 8080`
   - **Ingress:** Enabled, Accepting traffic from anywhere, Target port `8080`
   - **Scale:** **Min replicas = `0`**, Max replicas = `1` *(scale-to-zero = 0 Kč!)*
   - **Environment variables / Secrets:**
     - `DB_BACKEND=azure_sql`
     - `AZURE_SQL_CONNECTION_STRING=<tvůj connection string>`
     - `API_CORS_ORIGIN=https://analytics.mzapdata.com`
   - Zkopíruj si vygenerovanou HTTPS URL (např. `https://ca-mzap-analytics-api.<region>.azurecontainerapps.io`).

2. Ve stejném Container Apps Environment vytvoř **Container Apps Job** (např. `job-mzap-collector`):
   - **Trigger type:** Schedule, Cron expression: `0 * * * *` *(každou hodinu)*
   - **Image:** `ghcr.io/mikevanzap/mzap-data-analytics-collector:latest`
   - **Command:** výchozí (`python -m mzap_collector.cli collect`)
   - **Secrets / Env:** `DB_BACKEND=azure_sql`, `AZURE_SQL_CONNECTION_STRING`, `GSC_SERVICE_ACCOUNT_FILE` (nebo `GSC_ACCESS_TOKEN`), `IG_ACCESS_TOKEN`, `IG_APP_ID`, `IG_APP_SECRET`, `IG_ACCOUNT_ID`.

---

## Krok 4 — Azure Static Web Apps (Free) + WEDOS DNS pro `analytics.mzapdata.com`

1. V `rg-mzap-analytics` vytvoř **Static Web App** (Plan type: **Free**, Deployment source: **Other** nebo **GitHub**).
2. Zkopíruj **Deployment Token** a přidej ho v GitHub repozitáři:
   - **Settings → Secrets and variables → Actions → Secrets:**
     - `AZURE_STATIC_WEB_APPS_API_TOKEN` = `<token ze Static Web Apps>`
   - **Settings → Secrets and variables → Actions → Variables:**
     - `VITE_API_BASE_URL` = `https://ca-mzap-analytics-api.<region>.azurecontainerapps.io`
3. Spusť workflow **Deploy Dashboard to Azure Static Web Apps** (nebo pushni změnu) — dashboard se automaticky sestaví a nasadí!
4. **Připojení vlastní subdomény `analytics.mzapdata.com` u WEDOSu:**
   - V Azure Static Web App otevři **Settings → Custom domains → + Add → Custom domain on other DNS**.
   - Zadej `analytics.mzapdata.com` → vyber ověření přes **CNAME** (Azure ti ukáže cílovou adresu `<neco>.azurestaticapps.net`).
   - V administraci **WEDOS (`client.wedos.com`) → DNS → `mzapdata.com` → DNS záznamy → Nový záznam**:
     - **Název:** `analytics` *(jen subdoména, bez `.mzapdata.com`!)*
     - **TTL:** `300`
     - **Typ:** `CNAME`
     - **Data:** `<neco>.azurestaticapps.net`
     - Klikni **Uložit záznam** a nezapomeň na **Aplikovat změny**!
   - V Azure klikni **Add / Validate** — během pár minut Azure samo vystaví bezplatný HTTPS certifikát pro `https://analytics.mzapdata.com`.

---

## Krok 5 — Napojení Google Search Console API (0 Kč, 3 minuty)

Jakmile máš doménu `edouard-camians.com` ověřenou v Google Search Console:

1. Otevři https://console.cloud.google.com/ → vytvoř zdarma projekt např. `mzap-analytics` (nevyžaduje kartu).
2. V **APIs & Services → Library** vyhledej a zapni **Google Search Console API**.
3. V **IAM & Admin → Service Accounts** vytvoř účet např. `gsc-reader` → v záložce **Keys** vygeneruj **JSON klíč** (nikdy necommituj do gitu!).
4. Zkopíruj e-mail toho Service Accountu (např. `gsc-reader@mzap-analytics.iam.gserviceaccount.com`).
5. Otevři https://search.google.com/search-console → vyber `edouard-camians.com` → **Nastavení → Uživatelé a oprávnění → Přidat uživatele**:
   - Zadej e-mail Service Accountu, oprávnění: **Omezený** (nebo **Úplný** pro čtení).
6. Hotovo! Náš `collector/` už umí přes `GSC_SERVICE_ACCOUNT_FILE` denně stahovat všechna vyhledávací data zcela automaticky.

---

## Krok 6 — Vložení bez-cookie trackeru na `edouard-camians.com` (`EdouardWeb`)

Do `<head>` na webu `edouard-camians.com` stačí přidat jediný řádek (žádné cookies, žádná cookie lišta):

```html
<script defer
        src="https://analytics.mzapdata.com/mzap-tracker.js"
        data-project="edouard-camians"
        data-endpoint="https://ca-mzap-analytics-api.<region>.azurecontainerapps.io/api/collect"></script>
```
