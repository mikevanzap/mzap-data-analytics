# Collector & Lokální API (Python + Docker — 0 Kč provoz)

Kontejnerizovaný sběrač, databázová abstrakce (**SQLite lokálně ↔ Azure SQL Database Free Offer v produkci**), analytický engine pro výpočet hodinových diferencí a lokální HTTP API server pro dashboard i bez-cookie web tracker.

## Rychlý start lokálně (bez cloudu a bez externích závislostí)

Z kořene repozitáře `MZAPDataAnalytics`:

```powershell
# 1. Inicializace lokální SQLite databáze + naplnění realistickými 60denními daty
$env:PYTHONPATH="collector/src"
python3.11 -m mzap_collector.cli seed

# 2. Kontrola KPI souhrnu z konzole
python3.11 -m mzap_collector.cli summary --project-id edouard-camians

# 3. Spuštění lokálního API serveru (Read API + Bez-cookie Ingest /api/collect)
python3.11 -m mzap_collector.cli serve
```

## Spuštění unit testů

```powershell
$env:PYTHONPATH="collector/src"
python3.11 -m unittest discover -s collector/tests -v
```

## Produkční běh s Azure SQL Free (Docker / Azure Container Apps Job)

```bash
docker build -f collector/Dockerfile -t mzap-collector:latest .
docker run --rm --env-file .env mzap-collector:latest
```

V produkci nastav v `.env` (nebo Azure Container Apps secrets):
- `DB_BACKEND=azure_sql`
- `AZURE_SQL_CONNECTION_STRING=...` (Azure SQL Database Free Offer s volbou *Auto-pause database until next month*)
- `IG_ACCESS_TOKEN`, `IG_APP_ID`, `IG_APP_SECRET`, `IG_ACCOUNT_ID`
- `GSC_SERVICE_ACCOUNT_FILE` (nebo `GSC_ACCESS_TOKEN`)

## Automatické konektory
1. `instagram.py` — hodinové snapshoty čerstvých příspěvků (< 7 dní) pomocí aktuálních metrik (`views`, `reach`, `saved`, `shares`, `total_interactions`, `like_count`, `comments_count` — bez legacy `impressions`/`plays`) + automatický refresh 60denního tokenu.
2. `gsc.py` — denní stahování dotazů, pozic, kliků a CTR z Google Search Console API.
3. `facebook.py` — volitelný sběrač pro Facebook Page.
4. `aggregator.py` — výpočet hodinových diferencí (`Δ likes`, `Δ comments`, `Δ views`), heatmapy Den × Hodina, korelace IG → Web a detekce SEO příležitostí na 2. stránce Googlu.
