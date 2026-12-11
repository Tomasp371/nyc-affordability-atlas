# NYC True Affordability Heatmap

A data-cleaning, spatial-analytics, and interactive visualization portfolio project measuring **True Cost of Living & Livability** across New York City's 197 residential neighborhoods (2020 Neighborhood Tabulation Areas).

Unlike rent-only housing maps, this project reconciles **9 raw, messy public datasets** across mismatched geographic boundaries (Census Tracts, NY State Counties, point coordinates, legacy 2010 NTA labels, and 2020 NTAs) to combine:

1. **Housing & Rent Burden** — US Census 2024 ACS 5-Year Estimates (`B01003`, `B19013`, `B25003`, `B25064`, `B25070`)
2. **Transport Cost & Subway Access** — US Census 2024 ACS Commute/Vehicles (`B08201`, `B08301`, `B08303`) + MTA Subway Stations (`39hk-dx4f`)
3. **Food & Grocery Affordability** — NYS Retail Food Stores (`9a8c-vfzj`) — supermarket vs. bodega markup ratio + normalized chain price tiers
4. **Dining & Leisure Access** — NYC DOHMH Restaurant Inspections (`43nn-pn8j`), NYS Liquor Authority Active Licenses (`9s3h-dpkz`), and NYC Parks Properties (`enfh-gkve`)
5. **Housing Quality ("Cheap Rent Trap" Risk)** — NYC HPD Housing Maintenance Code Violations, 2026 YTD (`wvxf-dwi5`)

---

## Project Status

- [x] **Phase 1 — Raw Ingestion & Empirical Profiling**
  - All 18 raw files (~760 MB) downloaded via reproducible stdlib script (`src/ingest.py`)
  - SHA-256 inventory logged in [`data/raw/manifest.json`](data/raw/manifest.json)
  - Empirical messiness audit generated in [`reports/raw_data_profile.md`](reports/raw_data_profile.md)
  - Full passoff specification written in [`HANDOFF.md`](HANDOFF.md)
- [x] **Phase 2 — Modular data cleaning and spatial joins**
- [x] **Phase 3 — NTA mart, composite index and pytest suite**
- [x] **Phase 4 — [Data quality audit](reports/data_quality_audit.md) and [standalone interactive atlas](output/nyc_affordability_map.html)**

## Census tract detail

In the [offline atlas](output/nyc_affordability_map.html#tracts), choose **Census tracts** for citywide detail or **Explore census tracts** in a neighborhood profile. The household budget and ceiling carry across. Inspect the 11-digit GEOID, published dollar estimates, 90% margins and open-ended values in the [tract CSV](data/processed/nyc_tract_affordability.csv). The [tract audit](reports/tract_data_audit.md) links the raw fields, boundaries and Census code definitions and reconciles missing estimates and spatial joins.

## Build and verify

From this folder, with Python 3.11 or newer and the frozen inputs in place, run the following commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/run_pipeline.py
pytest
```

The build verifies all 18 SHA-256 hashes, creates the source-level interim tables, and writes the tabular Parquet, CSV and WGS84 GeoJSON to [data/processed](data/processed/). Open the HTML atlas directly in a browser. Its map library, geometries, controls and comparison data are embedded for offline use. The [audit](reports/data_quality_audit.md) documents the eligibility rules, metric denominators, model assumptions and rank changes.

---

## Repository Layout

```text
nyc-affordability-heatmap/
├── HANDOFF.md               # Complete technical specification for agent passoff
├── README.md
├── requirements.txt
├── data/
│   ├── raw/                 # Immutable raw downloads + manifest.json
│   ├── interim/             # Cleaned per-dataset tables
│   └── processed/           # Final NTA-level analytical mart (Parquet/CSV/GeoJSON)
├── src/
│   ├── ingest.py            # Reproducible raw data downloader (stdlib-only)
│   ├── inspect_raw.py       # Empirical raw messiness profiler
│   ├── clean_*.py           # Source-specific cleaning and aggregation
│   ├── build_mart.py        # Eligibility, scores, ranks and exports
│   ├── build_viz.py         # Offline Folium atlas
│   └── run_pipeline.py      # Phases 2–4 entry point
├── tests/                   # Automated data-quality & pipeline tests
├── reports/
│   ├── raw_data_profile.md  # Observed raw schema quirks & messiness counts
│   └── data_quality_audit.md
└── output/                  # Final interactive HTML heatmap & charts
```

---

## Reproducing Raw Data Ingestion

```bash
python src/ingest.py          # Idempotent download of all 18 raw datasets
python src/inspect_raw.py     # Regenerate reports/raw_data_profile.md
```
