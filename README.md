# MZAPDataAnalytics

Plně automatický multi-project webový, SEO a Instagram/social analytický dashboard s hodinovým snapshotováním metrik, nulovými provozními náklady (**0 Kč**) a **bez cookies**.

- **Pilotní projekt:** Edouard Camian's (`edouard-camians.com` + Instagram)
- **Připraveno pro libovolný počet projektů:** `mzapdata.com`, `weather.mzapdata.com`, `garden.mzapdata.com` a další weby / účty.

## Struktura projektu

- [`docs/architecture.md`](docs/architecture.md) — detailní návrh 0 Kč architektury (Azure Container Apps Jobs, Azure SQL Free, Instagram Graph API, GSC API, bez-cookie tracker)
- [`docs/schema.sql`](docs/schema.sql) — přenositelný datový model (SQLite lokálně)
- [`docs/schema.azure.sql`](docs/schema.azure.sql) — produkční T-SQL schéma pro **Azure SQL Database Free Offer**
- [`collector/`](collector/README.md) — Python collector (`Dockerfile`, SQLite ↔ Azure SQL abstrakce, IG/GSC/FB konektory, analytický agregátor, seeder realistických dat, lokální API server + unit testy)
- [`tracker/`](tracker/README.md) — lehký (< 2 KB) bez-cookie měřicí skript (`mzap-tracker.js`) + produkční ingest šablony (Azure Functions / Cloudflare Worker)
- [`dashboard/`](dashboard/README.md) — interaktivní dashboard (**React + TypeScript + Vite + Apache ECharts**, CZ/EN, Dark/Light)
- [`.env.example`](.env.example) — šablona proměnných prostředí (nikdy necommitovat `.env` ani tajné klíče!)

## Rychlé lokální spuštění (v1 bez nutnosti cloudu)

```powershell
# 1. Inicializace lokální SQLite DB + 60denní realistická data (Edouard Camian's + MZAPData)
$env:PYTHONPATH="collector/src"
python3.11 -m mzap_collector.cli seed

# 2. Spuštění lokálního Read + Bez-cookie Ingest API (http://127.0.0.1:8787)
python3.11 -m mzap_collector.cli serve
```

V druhém okně terminálu:

```powershell
cd dashboard
npm install
npm run dev
```

Dashboard poběží na `http://127.0.0.1:5173`.
