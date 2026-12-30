# Web Tracker (bez cookies, < 2 KB, GDPR friendly)

Lehký měřicí skript ([mzap-tracker.js](mzap-tracker.js)) určený k vložení na `edouard-camians.com` (`EdouardWeb`) a libovolný další web pod `mzapdata.com`.

## Nasazení na web (1 řádek v `<head>`)

```html
<script defer
        src="/mzap-tracker.js"
        data-project="edouard-camians"
        data-endpoint="https://TVUJ-ENDPOINT/api/collect"></script>
```

## Co skript odesílá (100% anonymně, bez cookie lišty)
- `project_id` — identifikátor projektu (např. `edouard-camians`, `mzapdata`)
- `path` — navštívená cesta (např. `/vystavy`, `/o-eddiem`)
- `referrer_host` — pouze doména zdroje (např. `l.instagram.com`, `www.google.com`, `search.seznam.cz`)
- `utm_source`, `utm_medium`, `utm_campaign` — pro přesné měření prokliků z Instagram bio/Stories/Reels
- `device_type` — `mobile` | `desktop` | `tablet`
- **Žádné cookies**, žádné `localStorage`, žádné ukládání IP adres ani osobních údajů.

## Ingest endpointy (0 Kč provoz)
- **Lokální vývoj:** vestavěný endpoint `POST http://127.0.0.1:8787/api/collect` v `collector/` (zapisuje do lokální SQLite).
- **Produkce (Azure SQL Free):** [ingest-azure-function.py](ingest-azure-function.py) (Azure Functions Consumption Free Grant: 1 mil. volání/měsíc zdarma).
- **Volitelná edge vrstva pro zemi bez IP:** [ingest-cloudflare-worker.js](ingest-cloudflare-worker.js) přidá `CF-IPCountry` z Cloudflare edge bez ukládání IP adresy.
