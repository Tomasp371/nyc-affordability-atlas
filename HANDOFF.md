# Agent Handoff Specification — NYC True Affordability Heatmap

> **Status:** Phase 1 (Raw Data Ingestion & Empirical Profiling) is **COMPLETE**.  
> **Next Owner:** Astra Agent — execute Phase 2 (Data Cleaning & Spatial Joins), Phase 3 (Feature Engineering & Quality Tests), and Phase 4 (Data Quality Audit & Interactive Heatmap Visualization).

---

## Quick-Start Prompt for the Receiving Agent

If you are the Astra agent picking up this repo, start here:
1. Read this file (`HANDOFF.md`) and `reports/raw_data_profile.md` completely.
2. Verify all 18 raw files exist via `data/raw/manifest.json` — **do NOT re-download or modify anything inside `data/raw/`**.
3. Install dependencies from `requirements.txt` (ideally into `.venv`).
4. Build the modular cleaning pipeline (`src/`), analytical NTA mart (`data/processed/`), automated tests (`tests/`), before/after audit report (`reports/data_quality_audit.md`), and standalone interactive heatmap (`output/nyc_affordability_map.html`).
5. Run `pytest` and verify every acceptance criterion at the bottom of this document.

---

## 1. Project Goal & Portfolio Angle

**Audience:** Hiring managers for **Data Analyst** (primary) and **Data Visualization** (secondary) roles.

Most NYC affordability maps plot only median rent. This project builds a **True Cost of Living & Livability Heatmap** across NYC's **197 residential 2020 Neighborhood Tabulation Areas (NTAs)** by unifying **9 genuinely messy public datasets** across 5 dimensions:
1. **Housing Cost & Burden** (Median gross rent, median household income, rent-to-income ratio, % rent-burdened and % severely burdened).
2. **Transport Cost & Transit Access** (Estimated monthly transport spend blending OMNY transit fares vs. car-ownership costs in transit deserts + deduplicated MTA subway complex access).
3. **Food & Grocery Affordability** (Full-service supermarket access vs. bodega-only markup risk, plus messy DBA chain classification into Budget vs. Mid-Tier vs. Premium grocery tiers).
4. **Dining & Leisure Access** (Deduplicated restaurant density, cuisine diversity, on-premises bar/nightlife density, and usable public park acreage per 1,000 residents).
5. **Housing Quality / "Cheap Rent Trap" Overlay** (2026 YTD HPD Housing Maintenance Code Violations — specifically Open Class C *Immediately Hazardous* and `rentimpairing` violations normalized per 1,000 renter-occupied housing units).

**Core Portfolio Proof Point:** Demonstrate how naive aggregation of the raw files produces wildly wrong results (e.g., `-666666666` Census sentinels corrupting averages, 9.3x DOHMH violation-row inflation, legacy 2010 NTA labels in HPD, cemeteries/airports polluting neighborhood rankings), then prove the cleaned output with automated tests and a polished interactive map.

---

## 2. Raw Data Inventory (Immutable — Already Downloaded)

All files live in `data/raw/` (759.83 MB total, 18 files, SHA-256 verified in `data/raw/manifest.json`). Reproducible via `python src/ingest.py`. Full empirical profile is in `reports/raw_data_profile.md`.

| # | Dataset | Local Path | Rows / Features | Key Empirical Messiness Observed |
|---|---|---|---:|---|
| 1 | NYC 2020 NTAs (GeoJSON spine) | `data/raw/nyc_2020_ntas.geojson` | 262 | **197** residential (`ntatype='0'`) + **65** non-residential (parks, airports, cemeteries, Navy Yard, Rikers) |
| 2 | NYC 2020 Census Tracts | `data/raw/nyc_2020_census_tracts.csv` & `.geojson` | 2,325 | 11-digit `geoid` (`36061000100`) maps cleanly to `nta2020` |
| 3 | US Census 2024 ACS 5-Yr (8 tables + dictionary) | `data/raw/census_acs2024_5yr/*.dat` & `ACS20245YR_Table_Shells_filtered.txt` | 2,327 tracts each | Pipe-delimited; 20-char `GEO_ID` (`1400000US...`); **128** `-666666666` sentinels in `B19013` and **142** in `B25064`; **+2 extra tracts** not in NYC shoreline GeoJSON |
| 4 | MTA Subway Stations | `data/raw/mta_subway_stations.csv` | 496 | **445** unique `Complex ID`s (multi-line hubs duplicated across rows); non-standard borough codes (`Bk`, `M`, `Q`, `Bx`, `SI`) |
| 5 | NYS Retail Food Stores | `data/raw/nys_retail_food_stores.csv` | 23,664 (11,159 NYC) | Statewide dump using NY County names (`KINGS`, `NEW YORK`, `RICHMOND`); **2,710 (24.3%)** NYC rows have `Square Footage` = `0` or blank; **227 (2.0%)** missing/bad `Georeference`; fragmented `DBA Name` spellings (`C TOWN` vs `C TOWN SUPERMARKET`, `FINE FARE` vs `FINE FARE SUPERMARKET`) |
| 6 | NYC DOHMH Restaurant Inspections | `data/raw/nyc_dohmh_restaurant_inspections.csv` | 294,597 | Only **31,509** unique `CAMIS` (**9.3x duplication**); **4,147** placeholder `01/01/1900` dates; **4,622** missing/`(0,0)` coords; **51.0%** missing `GRADE`; **278** rows with `BORO='0'` |
| 7 | NYS Liquor Active Licenses | `data/raw/nys_liquor_active_licenses.csv` | 58,296 (24,674 NYC) | Statewide dump; **382 (1.5%)** NYC rows missing `Georeference`; mixes on-premises bars/restaurants with off-premises liquor stores/groceries (`Description` / `Class` columns) |
| 8 | NYC Parks Properties | `data/raw/nyc_parks_properties.geojson` | 2,061 | Single-letter DPR borough codes (`B`, `Q`, `X`, `M`, `R`); includes **356 `Triangle/Plaza`** traffic islands & medians mixed with real parks |
| 9 | NYC HPD Violations (2026 YTD: Jan 1 – Dec 2, 2026) | `data/raw/nyc_hpd_violations_2026_ytd.csv` | 888,193 | **551,298 Open** / **336,895 Close**; Class C = **250,488**, Class B = **357,973**, Class A = **213,712**, Class I = **66,020**; 828 missing `bbl`, 128 missing coords; **built-in `nta` uses legacy 2010 NTA text names — do NOT join directly to `nta2020`** |

---

## 3. Target Architecture & Module Plan

Organize all new code cleanly under `src/` so each cleaning step is testable and reproducible:

```
src/
├── ingest.py              # [DONE] Raw data downloader
├── inspect_raw.py         # [DONE] Empirical raw data profiler
├── geo_utils.py           # Shared CRS (EPSG:4326 <-> EPSG:2263 NY State Plane ft), spatial join helpers, WKT point parser
├── clean_census.py        # ACS 2024 sentinel cleaning + tract->NTA population/household-weighted aggregation
├── clean_transit.py       # MTA Complex deduplication + spatial join + monthly transport cost estimation
├── clean_food.py          # NYS Retail Food Stores NYC filter + DBA normalization/fuzzy chain tiering + supermarket vs bodega metrics
├── clean_leisure.py       # DOHMH CAMIS deduplication + NYS Liquor on-premises filter + NYC Parks spatial intersection
├── clean_hpd.py           # HPD 2026 YTD spatial join to 2020 NTAs + severity/open/rent-impairing aggregation
├── build_mart.py          # Unifies all 5 pillars onto 2020 NTAs, computes composite True Affordability Index, exports processed files
├── build_viz.py           # Generates interactive multi-layer HTML heatmap + comparison charts
└── run_pipeline.py        # End-to-end orchestrator running all stages + logging before/after audit stats
```

Intermediate cleaned files should be written to `data/interim/` (Parquet preferred), and final analytical datasets to `data/processed/`:
- `data/processed/nyc_nta_affordability.parquet`
- `data/processed/nyc_nta_affordability.csv`
- `data/processed/nyc_nta_affordability.geojson` (simplified geometry + all metrics for mapping)

---

## 4. Detailed Cleaning & Feature Engineering Rules

### Geographic Spine (`nyc_2020_ntas.geojson`)
- Use `nta2020` as the **canonical primary key** across the entire project.
- Keep all 262 polygons in the GeoJSON for map completeness, with a boolean flag `is_residential = (ntatype == '0')` (197 residential neighborhoods).
- Compute composite rankings and percentile scores **strictly across residential NTAs** with sufficient population (document threshold, e.g., `population >= 1,000` and non-null median rent/income; clearly flag excluded edge NTAs in the audit report).
- Use projected CRS **`EPSG:2263`** (NAD83 / New York Long Island, US feet) for all area, density, and distance/buffer calculations; export web map GeoJSON in **`EPSG:4326`**.

### Pillar 1 — Housing & Income (`clean_census.py`)
- Read `ACS20245YR_Table_Shells_filtered.txt` to map exact column codes (verify every code programmatically against the table shells — do not guess sub-columns).
- Strip `1400000US` from `GEO_ID` to produce 11-digit `geoid` and join to `nyc_2020_census_tracts.csv` (`geoid -> nta2020`). Document the 2 unmatched Census tracts in the audit report.
- Replace all Census negative sentinel values (`<= -222222222`, e.g., `-666666666`) with `NaN` **before** any aggregation.
- Aggregate tract-level counts directly by `nta2020` (`SUM`):
  - `population` (`B01003`)
  - `occupied_housing_units`, `owner_occupied_units`, `renter_occupied_units` (`B25003`)
  - `rent_burdened_30pct_plus_units`, `severely_burdened_50pct_plus_units`, `rent_burden_denominator_units` (`B25070` — exclude `"Not computed"` from denominator!)
  - Commute & vehicle counts (`B08301`, `B08303`, `B08201`)
- Roll up tract-level **medians** (`B19013` median income, `B25064` median gross rent) to NTA using **weighted averages** (weight `B19013` by `occupied_housing_units`, weight `B25064` by `renter_occupied_units`, excluding `NaN` tracts) — explicitly note this approximation in the methodology report.
- Derived metrics:
  - `median_gross_rent_monthly`
  - `median_household_income`
  - `rent_to_income_pct = (median_gross_rent_monthly * 12) / median_household_income * 100`
  - `pct_rent_burdened_30` & `pct_severely_burdened_50`

### Pillar 2 — Transport Cost & Transit Access (`clean_transit.py`)
- Deduplicate `mta_subway_stations.csv` by `Complex ID` (496 rows → 445 unique complexes), preserving unique union of `Daytime Routes` per complex and ADA accessibility flag.
- Standardize borough codes (`Bk -> Brooklyn`, `M -> Manhattan`, `Q -> Queens`, `Bx -> Bronx`, `SI -> Staten Island`).
- Spatially join unique subway complexes to 2020 NTAs (`within`), AND compute a **0.5-mile buffer / nearest-complex distance** from each NTA centroid or polygon so neighborhoods right next to a station across an avenue boundary aren't unfairly scored as zero-transit.
- From ACS `B08201` (vehicles available), `B08301` (commute mode), and `B08303` (travel time brackets):
  - `pct_zero_vehicle_households`
  - `pct_car_commuters` (drove alone + carpooled) & `pct_transit_commuters`
  - `est_mean_commute_minutes` (midpoint-weighted estimate across `B08303` time brackets)
- **Estimated Monthly Transport Cost (`est_monthly_transport_usd`):** Build a transparent, documented structural model per household/adult, e.g.:
  - Baseline NYC transit commuter cost: ~\$132/mo (MTA OMNY weekly cap × 4.33 weeks) for transit commuters.
  - Car ownership/commuter cost: document a transparent NYC-calibrated monthly figure (e.g., ~\$650–\$750/mo covering NYC auto insurance, gas, maintenance, and parking/tolls) applied proportionally to `% households with 1+ vehicles` (or `% car commuters` + vehicle share), while walk/bike/WFH share lowers commute spend.
  - Clearly document the exact formula and assumptions in `reports/data_quality_audit.md` and tooltip copy so it reads as an honest, defensible analyst model.

### Pillar 3 — Food & Grocery Affordability (`clean_food.py`)
- Filter `nys_retail_food_stores.csv` to the 5 NYC counties (`BRONX`, `KINGS`, `NEW YORK`, `QUEENS`, `RICHMOND`), mapping County → NYC Borough (`KINGS -> Brooklyn`, `NEW YORK -> Manhattan`, `RICHMOND -> Staten Island`).
- Parse `Georeference` (`POINT (lon lat)`) into coordinates; quantify and document the ~227 rows with missing/invalid geometry (optionally evaluate ZIP fallback vs. dropping from spatial join, and document the decision).
- Handle the **24.3% missing/`0` `Square Footage`** issue cleanly: do NOT blindly treat `0` sq ft as a tiny bodega without flagging it! Separate `sqft_known` vs `sqft_missing`, and inspect `Establishment Type` + `DBA Name` patterns.
- **Chain Normalization & Tier Classification (high-value analyst showcase!):**
  - Normalize `DBA Name` (uppercase, strip punctuation, collapse whitespace, strip store numbers like `#123` and generic suffixes like `INC`, `LLC`, `CORP`, `SUPERMARKET`, `MKT`).
  - Use deterministic rules + `rapidfuzz` fuzzy grouping (audited and logged!) to classify known NYC chains into clear price tiers:
    - **Budget / Value Chains:** Aldi, Lidl, Trader Joe's, Food Bazaar, Western Beef, Target (grocery), Costco, BJ's, ShopRite, Stop & Shop, Fine Fare, C-Town, Key Food, Bravo, Compare Foods, Foodtown, Ideal Food Basket, Met Food, Associated, Pioneer, H Mart / 99 Ranch / Asian supermarkets (document every tier assignment!).
    - **Premium / High-Markup Chains:** Whole Foods, Wegmans (or Mid-Premium), Citarella, Eataly, Morton Williams, Gristedes, D'Agostino, Westside Market, Fairway, Gourmet Garage, Brooklyn Fare, Butterfield Market, Dean & DeLuca / Erewhon-style specialty grocers.
    - **Small Bodegas / Convenience / Pharmacies:** Stores `< 2,500` sq ft (or CVS/Walgreens/Duane Reade/7-Eleven/deli/bodega/smoke shop patterns).
  - Compute per-NTA metrics:
    - `full_supermarkets_per_10k` (`Square Footage >= 5000` or verified full-service supermarket chain)
    - `bodega_to_supermarket_ratio` (measures "bodega markup / food swamp" exposure)
    - `pct_budget_grocery_share` vs `pct_premium_grocery_share`

### Pillar 4 — Dining & Leisure Access (`clean_leisure.py`)
- **DOHMH Restaurants:**
  - Deduplicate 294,597 violation rows to **1 row per unique `CAMIS`** (~31,509 restaurants), retaining each restaurant's **most recent valid inspection** (excluding placeholder `01/01/1900` dates when selecting latest grade/score, while flagging never-inspected new establishments separately).
  - Filter/flag missing or `(0, 0)` coordinates and `BORO == '0'`; spatially join valid points to 2020 NTAs.
  - Metrics per NTA: `restaurants_per_1k_pop`, `cuisine_diversity_shannon` (Shannon entropy across normalized cuisines), `pct_grade_a_restaurants` (among graded restaurants).
- **NYS Liquor Authority Active Licenses:**
  - Filter to NYC 5 counties; inspect `Description` / `Class` values to isolate **on-premises social/leisure venues** (bars, taverns, restaurants, clubs, catering/entertainment) vs. off-premises retail liquor/grocery stores.
  - Parse `Georeference` (`POINT (lon lat)`), spatially join to 2020 NTAs -> `on_premises_bars_per_1k_pop`.
- **NYC Parks Properties:**
  - Exclude non-recreational traffic strips/triangles (`Triangle/Plaza`, `Strip`, `Mall`, `Cemetery`, `Undeveloped`, `Lot`, `Parkway`) — document exact included vs. excluded `typecategory` list!
  - Intersect park polygons with 2020 NTA polygons in `EPSG:2263` (and optionally also capture **adjacent park access** within 0.25 miles so neighborhoods bordering Central Park or Prospect Park get credit — remember Central Park and Prospect Park are their *own* non-residential NTAs!! Huge NYC spatial-analysis gotcha!).
  - Metrics per NTA: `usable_park_acres_within_025mi`, `park_acres_per_1k_pop`.

### Pillar 5 — Housing Quality / HPD Violations (`clean_hpd.py`)
- Read `nyc_hpd_violations_2026_ytd.csv` (888,193 rows).
- **Critical Spatial Fix:** Do **NOT** trust HPD's built-in `nta` text field (it uses legacy 2010 NTA names). Spatially join valid `(longitude, latitude)` points to `nyc_2020_ntas.geojson` (verify bounding box inside NYC to catch outlier coordinates!). Log how many rows failed geocoding (~128).
- Aggregate per `nta2020`:
  - `hpd_total_violations_2026`
  - `hpd_open_violations_2026`
  - `hpd_open_class_c_2026` (Immediately Hazardous — heat/hot water, lead, pests, structural)
  - `hpd_open_class_b_2026` (Hazardous)
  - `hpd_rent_impairing_open_2026` (`rentimpairing == 'Y'`)
  - `hpd_distinct_buildings_with_open_c`
- Normalize by `renter_occupied_units` from ACS `B25003`:
  - `open_class_c_per_1k_renter_units` (our primary **Housing Quality / Slumlord Risk** metric!).

### Composite True Affordability Index (`build_mart.py`)
- Compute transparent, min-max or percentile-ranked sub-scores (0–100, where **100 = most affordable / best value**, **0 = least affordable / worst burden**) across residential NTAs:
  1. **Housing Affordability Score (40% weight):** combines median gross rent, rent-to-income ratio, and % rent-burdened.
  2. **Transport Affordability & Access Score (20% weight):** combines estimated monthly transport cost (inverted), subway complex access, and commute time.
  3. **Grocery Affordability Score (15% weight):** combines full-service supermarkets per 10k, bodega-to-supermarket ratio (inverted), and budget chain presence.
  4. **Dining & Leisure Livability Score (10% weight):** combines restaurant density, cuisine diversity, bar/social venues, and usable park access (including adjacent large parks!).
  5. **Housing Quality Score (15% weight):** inverted `open_class_c_per_1k_renter_units` and `rentimpairing` rate.
- Also compute a **Rent-Only Rank** vs. **True Affordability Rank** delta (`rank_shift_vs_rent_only`) so the report and map highlight the biggest **"Hidden Gems"** (moderate rent, low transport/grocery cost, great transit/parks, low HPD risk) vs. **"Cheap Rent Traps"** (low rent, high HPD Class C violations, food swamp, or high car-dependency cost).

---

## 5. Deliverables & Acceptance Criteria

The handoff work is **complete** when all of the following exist and pass verification:

1. **Reproducible End-to-End Pipeline:**
   - Running `python src/run_pipeline.py` runs cleanly from `data/raw/` -> `data/interim/` -> `data/processed/` -> `reports/data_quality_audit.md` -> `output/nyc_affordability_map.html` with zero manual intervention.
2. **Cleaned Analytical Mart (`data/processed/`):**
   - `nyc_nta_affordability.parquet`, `.csv`, and `.geojson` generated with clean, snake_case column names and zero raw Census sentinel values (`-666666666`, etc.).
3. **Automated Data Quality Tests (`tests/`):**
   - `pytest` passes 100%, verifying at minimum:
     - Primary key uniqueness (`nta2020` unique, 262 total rows, 197 residential rows).
     - Zero negative Census sentinel values anywhere in processed outputs.
     - Valid bounds on all percentages (`0 <= pct <= 100`), scores (`0 <= score <= 100`), and non-negative rates/counts.
     - DOHMH deduplication check (`unique CAMIS` matches cleaned row count, zero `1900-01-01` dates used as valid latest grades).
     - HPD spatial join check (rate of successfully matched points > 99%).
     - Sanity spot-checks on known NYC neighborhoods (e.g., Midtown/SoHo rent > South Bronx rent; Staten Island car ownership > Manhattan car ownership; Central Park-adjacent NTAs have non-zero park access).
4. **Data Quality & Insights Audit (`reports/data_quality_audit.md`):**
   - Before vs. After cleaning table across all 9 datasets with exact row/record counts and drop/fix percentages.
   - Documented analytical judgment calls (sentinel handling, square-footage missingness, chain tier rules, Central/Prospect Park adjacency fix, monthly transport cost formula).
   - Top 10 "True Affordability" neighborhoods vs. Top 10 "Rent-Only" neighborhoods, plus biggest "Hidden Gems" and "Cheap Rent Traps".
5. **Interactive Data Visualization (`output/nyc_affordability_map.html`):**
   - Standalone, self-contained HTML file (hostable on GitHub Pages) built with Folium / MapLibre / Plotly.
   - Interactive layer switcher for at least 6 choropleth views:
     1. **Overall True Affordability Index** (default)
     2. **Rent Burden & Median Rent**
     3. **Estimated Monthly Transport Cost**
     4. **Grocery Access & Price Tier**
     5. **Dining, Nightlife & Park Access**
     6. **Housing Quality Risk (HPD Open Class C Violations)**
   - Rich hover tooltips AND clickable neighborhood detail popups showing the full 5-pillar breakdown, raw metrics (median rent, income, est. transport \$/mo, supermarkets, HPD Class C rate), and rank shift vs. rent-only.
   - Clean, non-overlapping legend, clear visual distinction for non-residential polygons (parks, airports, cemeteries shaded neutral gray), and a concise title/methodology banner.
