"""
Empirical raw-data profiler for the NYC True Affordability Heatmap project.

Reads data/raw/manifest.json and scans every downloaded raw file (without modifying
any data) to quantify actual messiness, schema quirks, sentinel values, missing
coordinates, duplication ratios, and join-key formats.

Writes: reports/raw_data_profile.md

Usage:
    python src/inspect_raw.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ACS_DIR = RAW_DIR / "census_acs2024_5yr"
MANIFEST_PATH = RAW_DIR / "manifest.json"
REPORT_PATH = PROJECT_ROOT / "reports" / "raw_data_profile.md"

csv.field_size_limit(min(sys.maxsize, 10_000_000))

NYC_COUNTIES_UPPER = {"BRONX", "KINGS", "NEW YORK", "QUEENS", "RICHMOND"}
SENTINELS = {"-666666666", "-222222222", "-333333333", "-555555555", "-888888888", "-999999999"}


def read_csv_rows(path: Path, delimiter: str = ",") -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        return list(reader.fieldnames or []), list(reader)


def profile_ntas() -> list[str]:
    path = RAW_DIR / "nyc_2020_ntas.geojson"
    data = json.loads(path.read_text(encoding="utf-8"))
    feats = data.get("features", [])
    ntatype_counts = Counter(str(f["properties"].get("ntatype", "")) for f in feats)
    boro_counts = Counter(str(f["properties"].get("boroname", "")) for f in feats)
    non_res_examples = [
        f"{f['properties'].get('nta2020')} ({f['properties'].get('ntaname')}, ntatype={f['properties'].get('ntatype')})"
        for f in feats
        if str(f["properties"].get("ntatype", "")) != "0"
    ][:6]
    return [
        "### 1. NYC 2020 Neighborhood Tabulation Areas (`data/raw/nyc_2020_ntas.geojson`)",
        f"- **Total polygons:** {len(feats):,}",
        f"- **By `boroname`:** {dict(boro_counts.most_common())}",
        f"- **By `ntatype`:** {dict(ntatype_counts.most_common())} (`0` = residential neighborhood; non-`0` = parks, airports, cemeteries, Rikers, etc.)",
        f"- **Sample non-residential polygons to flag/separate:** {', '.join(non_res_examples)}",
        "",
    ]


def profile_census_tracts() -> tuple[list[str], set[str]]:
    path = RAW_DIR / "nyc_2020_census_tracts.csv"
    cols, rows = read_csv_rows(path)
    geoids = {r.get("geoid", "").strip() for r in rows if r.get("geoid")}
    ntas = {r.get("nta2020", "").strip() for r in rows if r.get("nta2020")}
    missing_nta = sum(1 for r in rows if not r.get("nta2020", "").strip())
    lines = [
        "### 2. NYC 2020 Census Tracts Crosswalk (`data/raw/nyc_2020_census_tracts.csv` & `.geojson`)",
        f"- **Total tracts:** {len(rows):,} | **Unique `geoid`:** {len(geoids):,} | **Unique `nta2020`:** {len(ntas):,}",
        f"- **Missing `nta2020`:** {missing_nta:,}",
        f"- **Key columns:** `{', '.join(cols[:12])}`",
        "- **Join quirk:** NYC Open Data uses 11-digit `geoid` (e.g., `36061000100`), whereas Census ACS `.dat` files use 20-char `GEO_ID` (`1400000US36061000100`). Strip the `1400000US` prefix to join.",
        "",
    ]
    return lines, geoids


def profile_acs(nyc_geoids: set[str]) -> list[str]:
    lines = ["### 3. US Census 2024 ACS 5-Year Tables (`data/raw/census_acs2024_5yr/*.dat`)"]
    dat_files = sorted(ACS_DIR.glob("acsdt5y2024-*_nyc_tracts.dat"))
    for p in dat_files:
        with p.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.reader(f, delimiter="|")
            header = next(reader, [])
            rows = list(reader)
        est_indices = [i for i, c in enumerate(header) if "_E" in c]
        sentinel_hits = Counter()
        empty_est = 0
        geoids_in_acs = set()
        for r in rows:
            if r:
                gid = r[0].replace("1400000US", "").strip()
                geoids_in_acs.add(gid)
            for idx in est_indices:
                val = r[idx].strip() if idx < len(r) else ""
                if val in SENTINELS:
                    sentinel_hits[val] += 1
                elif val in ("", ".", "null"):
                    empty_est += 1
        unmatched = len(geoids_in_acs - nyc_geoids)
        missing_from_acs = len(nyc_geoids - geoids_in_acs)
        lines.append(
            f"- **`{p.name}`:** {len(rows):,} tracts, {len(header)} cols "
            f"| Estimate sentinel cells: {dict(sentinel_hits) if sentinel_hits else '0'} "
            f"| Blank estimate cells: {empty_est:,} "
            f"| Tract mismatch vs NYC GeoJSON: +{unmatched} extra / -{missing_from_acs} missing"
        )
    lines.append("- **Metadata dictionary:** `data/raw/census_acs2024_5yr/ACS20245YR_Table_Shells_filtered.txt` maps every `_E###` / `_M###` column to its official Census label.")
    lines.append("")
    return lines


def profile_mta() -> list[str]:
    path = RAW_DIR / "mta_subway_stations.csv"
    cols, rows = read_csv_rows(path)
    complexes = {r.get("Complex ID", "").strip() for r in rows if r.get("Complex ID")}
    boros = Counter(r.get("Borough", "").strip() for r in rows)
    missing_geo = sum(
        1 for r in rows if not r.get("GTFS Latitude", "").strip() or not r.get("GTFS Longitude", "").strip()
    )
    ada = Counter(r.get("ADA", "").strip() for r in rows)
    return [
        "### 4. MTA Subway Stations (`data/raw/mta_subway_stations.csv`)",
        f"- **Total station rows:** {len(rows):,} | **Unique `Complex ID`:** {len(complexes):,} (multi-line complexes appear on multiple rows!)",
        f"- **Borough codes (non-standard):** {dict(boros.most_common())}",
        f"- **Missing lat/lon:** {missing_geo:,} | **ADA values:** {dict(ada.most_common())}",
        f"- **Columns:** `{', '.join(cols)}`",
        "",
    ]


def profile_retail_food() -> list[str]:
    path = RAW_DIR / "nys_retail_food_stores.csv"
    cols, rows = read_csv_rows(path)
    nyc_rows = [r for r in rows if r.get("County", "").strip().upper() in NYC_COUNTIES_UPPER]
    county_counts = Counter(r.get("County", "").strip() for r in nyc_rows)
    zero_or_missing_sqft = 0
    missing_georef = 0
    est_types = Counter()
    for r in nyc_rows:
        sqft_raw = r.get("Square Footage", "").replace(",", "").strip()
        if not sqft_raw or sqft_raw == "0":
            zero_or_missing_sqft += 1
        georef = r.get("Georeference", "").strip()
        if not georef or "POINT" not in georef.upper():
            missing_georef += 1
        est_types[r.get("Establishment Type", "").strip()] += 1
    top_dbas = Counter(r.get("DBA Name", "").strip() for r in nyc_rows).most_common(8)
    return [
        "### 5. NYS Retail Food Stores (`data/raw/nys_retail_food_stores.csv`)",
        f"- **Statewide rows:** {len(rows):,} | **NYC 5-county rows:** {len(nyc_rows):,} ({len(nyc_rows)/max(len(rows),1)*100:.1f}%)",
        f"- **NYC County breakdown:** {dict(county_counts.most_common())}",
        f"- **NYC rows with `Square Footage` missing or 0:** {zero_or_missing_sqft:,} ({zero_or_missing_sqft/max(len(nyc_rows),1)*100:.1f}%)",
        f"- **NYC rows with missing/unparseable `Georeference`:** {missing_georef:,} ({missing_georef/max(len(nyc_rows),1)*100:.1f}%)",
        f"- **Top `Establishment Type` codes (NYC):** {dict(est_types.most_common(6))}",
        f"- **Top raw `DBA Name` strings (NYC):** {top_dbas}",
        f"- **Columns:** `{', '.join(cols)}`",
        "",
    ]


def profile_dohmh() -> list[str]:
    path = RAW_DIR / "nyc_dohmh_restaurant_inspections.csv"
    total = 0
    camis_set: set[str] = set()
    placeholder_1900 = 0
    bad_coords = 0
    missing_grade = 0
    boros = Counter()
    cuisines = Counter()
    cols: list[str] = []

    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames or [])
        for r in reader:
            total += 1
            c = r.get("CAMIS", "").strip()
            if c:
                camis_set.add(c)
            if r.get("INSPECTION DATE", "").strip() in ("01/01/1900", "1900-01-01"):
                placeholder_1900 += 1
            lat = r.get("Latitude", "").strip()
            lon = r.get("Longitude", "").strip()
            if not lat or not lon or lat in ("0", "0.0") or lon in ("0", "0.0"):
                bad_coords += 1
            if not r.get("GRADE", "").strip():
                missing_grade += 1
            boros[r.get("BORO", "").strip()] += 1
            cuisines[r.get("CUISINE DESCRIPTION", "").strip()] += 1

    dup_factor = total / max(len(camis_set), 1)
    return [
        "### 6. NYC DOHMH Restaurant Inspection Results (`data/raw/nyc_dohmh_restaurant_inspections.csv`)",
        f"- **Total rows:** {total:,} | **Unique restaurants (`CAMIS`):** {len(camis_set):,} (**{dup_factor:.1f}x row duplication** from 1-row-per-violation grain!)",
        f"- **Placeholder `01/01/1900` inspection dates (never-inspected records):** {placeholder_1900:,}",
        f"- **Missing or `(0, 0)` coordinates:** {bad_coords:,} ({bad_coords/max(total,1)*100:.1f}%)",
        f"- **Missing `GRADE`:** {missing_grade:,} ({missing_grade/max(total,1)*100:.1f}%)",
        f"- **`BORO` values (note `'0'` / blanks):** {dict(boros.most_common())}",
        f"- **Distinct `CUISINE DESCRIPTION` values:** {len(cuisines):,} | Top 5: {cuisines.most_common(5)}",
        f"- **Columns:** `{', '.join(cols)}`",
        "",
    ]


def profile_liquor() -> list[str]:
    path = RAW_DIR / "nys_liquor_active_licenses.csv"
    cols, rows = read_csv_rows(path)
    county_col = next((c for c in cols if "county" in c.lower()), "")
    georef_col = next((c for c in cols if "georef" in c.lower() or "location" in c.lower()), "")
    desc_col = next((c for c in cols if "description" in c.lower() or "type" in c.lower()), "")
    nyc_rows = [r for r in rows if r.get(county_col, "").strip().upper() in NYC_COUNTIES_UPPER] if county_col else []
    missing_geo = sum(1 for r in nyc_rows if not r.get(georef_col, "").strip()) if georef_col else 0
    top_desc = Counter(r.get(desc_col, "").strip() for r in nyc_rows).most_common(6) if desc_col else []
    return [
        "### 7. NYS Liquor Authority Active Licenses (`data/raw/nys_liquor_active_licenses.csv`)",
        f"- **Statewide rows:** {len(rows):,} | **NYC 5-county rows (`{county_col}`):** {len(nyc_rows):,}",
        f"- **NYC rows missing `{georef_col}`:** {missing_geo:,} ({missing_geo/max(len(nyc_rows),1)*100:.1f}%)",
        f"- **Top license types (`{desc_col}` in NYC):** {top_desc}",
        f"- **Columns:** `{', '.join(cols)}`",
        "",
    ]


def profile_parks() -> list[str]:
    path = RAW_DIR / "nyc_parks_properties.geojson"
    data = json.loads(path.read_text(encoding="utf-8"))
    feats = data.get("features", [])
    boros = Counter(str(f["properties"].get("borough", "")) for f in feats)
    cats = Counter(str(f["properties"].get("typecategory", "")) for f in feats)
    bad_acres = 0
    for f in feats:
        a = f["properties"].get("acres")
        try:
            if a is None or float(a) <= 0:
                bad_acres += 1
        except (ValueError, TypeError):
            bad_acres += 1
    return [
        "### 8. NYC Parks Properties (`data/raw/nyc_parks_properties.geojson`)",
        f"- **Total park polygons:** {len(feats):,}",
        f"- **`borough` codes (single-letter DPR codes):** {dict(boros.most_common())}",
        f"- **Missing or `<= 0` `acres`:** {bad_acres:,}",
        f"- **Top `typecategory` values (note triangles/strips/cemeteries vs real parks):** {cats.most_common(8)}",
        "",
    ]


def profile_hpd() -> list[str]:
    path = RAW_DIR / "nyc_hpd_violations_2026_ytd.csv"
    total = 0
    vids: set[str] = set()
    statuses = Counter()
    classes = Counter()
    boros = Counter()
    missing_coords = 0
    missing_nta = 0
    missing_bbl = 0
    min_date = ""
    max_date = ""
    cols: list[str] = []

    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames or [])
        for r in reader:
            total += 1
            vid = r.get("violationid", "").strip()
            if vid:
                vids.add(vid)
            statuses[r.get("violationstatus", "").strip()] += 1
            classes[r.get("class", "").strip()] += 1
            boros[r.get("boro", "").strip()] += 1
            if not r.get("latitude", "").strip() or not r.get("longitude", "").strip():
                missing_coords += 1
            if not r.get("nta", "").strip():
                missing_nta += 1
            if not r.get("bbl", "").strip():
                missing_bbl += 1
            dt = r.get("inspectiondate", "").strip()[:10]
            if dt:
                if not min_date or dt < min_date:
                    min_date = dt
                if not max_date or dt > max_date:
                    max_date = dt

    return [
        "### 9. NYC HPD Housing Maintenance Code Violations — 2026 YTD (`data/raw/nyc_hpd_violations_2026_ytd.csv`)",
        f"- **Total rows:** {total:,} | **Unique `violationid`:** {len(vids):,} | **Exact duplicate IDs:** {total - len(vids):,}",
        f"- **Inspection date span:** `{min_date}` to `{max_date}` (covers winter heating season + summer)",
        f"- **`violationstatus`:** {dict(statuses.most_common())}",
        f"- **`class` (A=Non-Hazardous, B=Hazardous, C=Immediately Hazardous, I=Info Order):** {dict(classes.most_common())}",
        f"- **`boro`:** {dict(boros.most_common())}",
        f"- **Missing `latitude`/`longitude`:** {missing_coords:,} ({missing_coords/max(total,1)*100:.1f}%) | **Missing `nta`:** {missing_nta:,} ({missing_nta/max(total,1)*100:.1f}%) | **Missing `bbl`:** {missing_bbl:,} ({missing_bbl/max(total,1)*100:.1f}%)",
        "- **Warning on HPD `nta` column:** HPD's built-in `nta` text field often uses **2010 NTA names** rather than 2020 NTA codes (`nta2020`)! Always verify and prefer spatial join (`latitude`/`longitude` -> 2020 NTA polygons) or Census Tract crosswalk.",
        f"- **Columns:** `{', '.join(cols)}`",
        "",
    ]


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        "# Raw Data Profile — NYC True Affordability Heatmap",
        "",
        f"Generated: `{datetime.now(timezone.utc).isoformat()}`  ",
        f"Total raw files: **{manifest['dataset_count']}** | Total disk footprint: **{manifest['total_size_bytes'] / 1e6:.2f} MB**",
        "",
        "## Inventory Summary",
        "",
        "| Dataset | Path | Rows / Features | Size (MB) |",
        "|---|---|---:|---:|",
    ]

    for ds in manifest["datasets"]:
        lines.append(
            f"| {ds['name']} | `{ds['relative_path']}` | {ds['row_or_feature_count']:,} | {ds['size_bytes'] / 1e6:.2f} |"
        )

    lines.extend(["", "## Empirical Messiness & Schema Findings", ""])
    lines.extend(profile_ntas())
    tract_lines, nyc_geoids = profile_census_tracts()
    lines.extend(tract_lines)
    lines.extend(profile_acs(nyc_geoids))
    lines.extend(profile_mta())
    lines.extend(profile_retail_food())
    lines.extend(profile_dohmh())
    lines.extend(profile_liquor())
    lines.extend(profile_parks())
    lines.extend(profile_hpd())

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote raw data profile to {REPORT_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
