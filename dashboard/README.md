# Dashboard UI (React + TypeScript + Vite + Apache ECharts, CZ/EN)

Interaktivní multi-project analytický dashboard bez cookies s nativní podporou češtiny (výchozí) a angličtiny.

## Lokální spuštění

1. Spusť lokální Python API server (z kořene repozitáře):
   ```powershell
   $env:PYTHONPATH="collector/src"
   python3.11 -m mzap_collector.cli seed
   python3.11 -m mzap_collector.cli serve
   ```
2. V druhém terminálu spusť dashboard:
   ```powershell
   cd dashboard
   npm install
   npm run dev
   ```
3. Otevři `http://127.0.0.1:5173`. Vite automaticky proxuje `/api/*` na `http://127.0.0.1:8787`.

## Pohledy v první verzi (v1)
1. **Přehled** — přepínač projektů (`Edouard Camian's`, `MZAPData`), KPI karty s trendy, denní návštěvnost webu podle kanálů, podíl zdrojů, zařízení, top stránky + tlačítko pro živý bez-cookie testovací ping.
2. **Heatmapa časů (Den × Hodina)** — interaktivní 7×24 ECharts heatmapa pro návštěvnost webu i hodinové přírůstky Instagramu (`Δ interakce`, `Δ lajky`, `Δ zobrazení`) + automatický výběr Top 3 časů publikace.
3. **IG Příspěvky & Korelace** — přehled příspěvků a Reels, detailní hodinová křivka růstu (kumulativní / Δ) spárovaná s přechody z Instagramu na web (`l.instagram.com` / UTM).
4. **SEO & Google** — vývoj kliků a zobrazení z Google Search Console, tabulka top dotazů a automatické karty **„SEO příležitosti — 2. stránka Googlu (pozice 6–15)“**.
5. **Publikum & Formáty** — denní vývoj sledujících a srovnání výkonu formátů (`REELS` vs. `CAROUSEL_ALBUM` vs. `IMAGE`).
