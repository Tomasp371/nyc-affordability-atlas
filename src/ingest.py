"""
Reproducible raw data ingestion for the NYC True Affordability Heatmap project.

Downloads raw, uncleaned public datasets from:
  - NYC Open Data (2020 NTAs, 2020 Census Tracts, DOHMH Restaurant Inspections,
    NYC Parks Properties, HPD Housing Maintenance Code Violations 2026 YTD)
  - NY State Open Data (MTA Subway Stations, NYS Retail Food Stores,
    NYS Liquor Authority Active Licenses)
  - US Census Bureau 2024 ACS 5-Year Table-Based Summary Files (NYC 5-county tracts)

Design principle:
  NO CLEANING IS PERFORMED HERE. The only filtering applied at ingestion time is:
    1. Geographic bounding of nationwide Census ACS .dat files to NYC 5-county tracts
       (preserving every raw sentinel value, MOE column, and formatting quirk).
    2. Temporal bounding of HPD Violations (10M+ full history) to 2026 YTD
       (inspectiondate >= 2026-01-01, capturing both winter heating season and summer,
       keeping all statuses Open/Close and all classes A/B/C/I).

Usage:
    python src/ingest.py
    python src/ingest.py --force
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ACS_DIR = RAW_DIR / "census_acs2024_5yr"
MANIFEST_PATH = RAW_DIR / "manifest.json"

USER_AGENT = "nyc-affordability-heatmap-ingest/1.0"

# NYC 5-county Census Tract GEO_ID prefixes (State 36 = NY):
# 005 = Bronx, 047 = Kings (Brooklyn), 061 = New York (Manhattan),
# 081 = Queens, 085 = Richmond (Staten Island)
NYC_TRACT_PREFIXES = (
    "1400000US36005",
    "1400000US36047",
    "1400000US36061",
    "1400000US36081",
    "1400000US36085",
)

ACS_TABLES = {
    "b01003": "Total Population",
    "b19013": "Median Household Income in the Past 12 Months",
    "b25064": "Median Gross Rent (Dollars)",
    "b25070": "Gross Rent as a Percentage of Household Income (Rent Burden)",
    "b25003": "Tenure (Owner-Occupied vs Renter-Occupied Housing Units)",
    "b08301": "Means of Transportation to Work",
    "b08303": "Travel Time to Work",
    "b08201": "Household Size by Vehicles Available",
}

ACS_BASE_URL = "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/"


def open_url(url: str, timeout: int = 120, retries: int = 4) -> Any:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            return urllib.request.urlopen(req, timeout=timeout)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_err = exc
            if attempt < retries:
                sleep_s = 2 ** attempt
                print(f"  [retry {attempt}/{retries}] {url} -> {exc}; waiting {sleep_s}s", flush=True)
                time.sleep(sleep_s)
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}") from last_err


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def count_csv_rows_and_cols(path: Path, delimiter: str = ",") -> tuple[int, list[str]]:
    csv.field_size_limit(min(sys.maxsize, 10_000_000))
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        header = next(reader, [])
        row_count = sum(1 for _ in reader)
    return row_count, header


def count_geojson_features_and_props(path: Path) -> tuple[int, list[str]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    features = data.get("features", [])
    props = list(features[0].get("properties", {}).keys()) if features else []
    return len(features), props


def download_direct(
    name: str,
    dataset_id: str,
    url: str,
    dest: Path,
    file_kind: str,
    filter_note: str,
    force: bool = False,
) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if force or not dest.exists() or dest.stat().st_size == 0:
        print(f"[downloading] {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        with open_url(url, timeout=180) as resp, tmp.open("wb") as out:
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
        tmp.replace(dest)
    else:
        print(f"[cached]      {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)

    if file_kind == "geojson":
        count, cols = count_geojson_features_and_props(dest)
    else:
        count, cols = count_csv_rows_and_cols(dest, delimiter=",")

    size_bytes = dest.stat().st_size
    print(f"[done]        {name}: {count:,} rows/features ({size_bytes / 1e6:.2f} MB)", flush=True)
    return {
        "name": name,
        "dataset_id": dataset_id,
        "url": url,
        "file_kind": file_kind,
        "filter_applied": filter_note,
        "relative_path": dest.relative_to(PROJECT_ROOT).as_posix(),
        "size_bytes": size_bytes,
        "row_or_feature_count": count,
        "columns": cols,
        "sha256": sha256_file(dest),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def download_socrata_monthly_csv(
    name: str,
    dataset_id: str,
    base_resource_url: str,
    date_col: str,
    year: int,
    dest: Path,
    month_limit: int = 250_000,
    force: bool = False,
) -> dict[str, Any]:
    """Download a large Socrata dataset partitioned by calendar month to avoid slow $order=:id scans."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    months = []
    for m in range(1, 13):
        start = f"{year}-{m:02d}-01T00:00:00"
        end = f"{year + 1}-01-01T00:00:00" if m == 12 else f"{year}-{m + 1:02d}-01T00:00:00"
        months.append((m, start, end))

    if force or not dest.exists() or dest.stat().st_size == 0:
        print(f"[downloading] {name} (12 monthly slices) -> {dest.relative_to(PROJECT_ROOT)}", flush=True)

        def fetch_month(m: int, start: str, end: str) -> tuple[int, bytes]:
            where = f"{date_col} >= '{start}' AND {date_col} < '{end}'"
            params = urllib.parse.urlencode({"$where": where, "$limit": month_limit})
            url = f"{base_resource_url}?{params}"
            with open_url(url, timeout=180) as resp:
                raw = resp.read()
            lines = raw.splitlines()
            row_count = max(len(lines) - 1, 0)
            if row_count >= month_limit:
                raise RuntimeError(
                    f"Month {year}-{m:02d} hit limit ({month_limit:,}); raise month_limit or sub-partition."
                )
            print(f"  [month {year}-{m:02d}] {row_count:,} rows ({len(raw) / 1e6:.2f} MB)", flush=True)
            return m, raw

        results: dict[int, bytes] = {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = [pool.submit(fetch_month, m, s, e) for m, s, e in months]
            for fut in as_completed(futs):
                m, raw = fut.result()
                results[m] = raw

        tmp = dest.with_suffix(dest.suffix + ".tmp")
        header_written = False
        with tmp.open("wb") as out:
            for m in range(1, 13):
                raw = results[m]
                if not raw:
                    continue
                first_nl = raw.find(b"\n")
                if first_nl == -1:
                    continue
                if not header_written:
                    out.write(raw)
                    if not raw.endswith(b"\n"):
                        out.write(b"\n")
                    header_written = True
                else:
                    body = raw[first_nl + 1 :]
                    if body:
                        out.write(body)
                        if not body.endswith(b"\n"):
                            out.write(b"\n")
        tmp.replace(dest)
    else:
        print(f"[cached]      {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)

    count, cols = count_csv_rows_and_cols(dest, delimiter=",")
    size_bytes = dest.stat().st_size
    where_clause = f"{date_col} >= '{year}-01-01T00:00:00' AND {date_col} < '{year + 1}-01-01T00:00:00'"
    print(f"[done]        {name}: {count:,} rows ({size_bytes / 1e6:.2f} MB)", flush=True)
    return {
        "name": name,
        "dataset_id": dataset_id,
        "url": f"{base_resource_url}?$where={urllib.parse.quote(where_clause)}",
        "file_kind": "csv",
        "filter_applied": where_clause,
        "relative_path": dest.relative_to(PROJECT_ROOT).as_posix(),
        "size_bytes": size_bytes,
        "row_or_feature_count": count,
        "columns": cols,
        "sha256": sha256_file(dest),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def download_acs_table_nyc(table_code: str, description: str, force: bool = False) -> dict[str, Any]:
    ACS_DIR.mkdir(parents=True, exist_ok=True)
    url = f"{ACS_BASE_URL}data/5YRData/acsdt5y2024-{table_code}.dat"
    dest = ACS_DIR / f"acsdt5y2024-{table_code}_nyc_tracts.dat"
    name = f"Census ACS 2024 5-Yr {table_code.upper()} ({description})"

    if force or not dest.exists() or dest.stat().st_size == 0:
        print(f"[streaming]   {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)
        tmp = dest.with_suffix(".dat.tmp")
        with open_url(url, timeout=180) as resp, tmp.open("w", encoding="utf-8", newline="\n") as out:
            header_line = resp.readline().decode("utf-8", errors="replace")
            out.write(header_line.rstrip("\r\n") + "\n")
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace")
                if line.startswith(NYC_TRACT_PREFIXES):
                    out.write(line.rstrip("\r\n") + "\n")
        tmp.replace(dest)
    else:
        print(f"[cached]      {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)

    count, cols = count_csv_rows_and_cols(dest, delimiter="|")
    if count < 2000:
        raise RuntimeError(
            f"Incomplete ACS stream for {table_code}: expected ~2,327 NYC tracts, got {count}. Re-run with --force."
        )
    size_bytes = dest.stat().st_size
    print(f"[done]        {name}: {count:,} NYC tracts ({size_bytes / 1e3:.1f} KB)", flush=True)
    return {
        "name": name,
        "dataset_id": f"acsdt5y2024-{table_code}",
        "url": url,
        "file_kind": "pipe_delimited_dat",
        "filter_applied": "GEO_ID prefix in NYC 5-county tracts (36005, 36047, 36061, 36081, 36085); cell values uncleaned",
        "relative_path": dest.relative_to(PROJECT_ROOT).as_posix(),
        "size_bytes": size_bytes,
        "row_or_feature_count": count,
        "columns": cols,
        "sha256": sha256_file(dest),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def download_acs_table_shells(force: bool = False) -> dict[str, Any]:
    ACS_DIR.mkdir(parents=True, exist_ok=True)
    url = f"{ACS_BASE_URL}documentation/ACS20245YR_Table_Shells.txt"
    dest = ACS_DIR / "ACS20245YR_Table_Shells_filtered.txt"
    wanted_tables = {code.upper() for code in ACS_TABLES}
    name = "Census ACS 2024 5-Yr Table Shells (Data Dictionary)"

    if force or not dest.exists() or dest.stat().st_size == 0:
        print(f"[streaming]   {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)
        tmp = dest.with_suffix(".txt.tmp")
        with open_url(url, timeout=120) as resp, tmp.open("w", encoding="utf-8", newline="\n") as out:
            header_line = resp.readline().decode("utf-8", errors="replace")
            out.write(header_line.rstrip("\r\n") + "\n")
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace")
                table_id = line.split("|", 1)[0].strip().upper()
                if table_id in wanted_tables:
                    out.write(line.rstrip("\r\n") + "\n")
        tmp.replace(dest)
    else:
        print(f"[cached]      {name} -> {dest.relative_to(PROJECT_ROOT)}", flush=True)

    count, cols = count_csv_rows_and_cols(dest, delimiter="|")
    if count < 50:
        raise RuntimeError(f"Incomplete ACS Table Shells stream: got {count} rows. Re-run with --force.")
    size_bytes = dest.stat().st_size
    print(f"[done]        {name}: {count:,} variable rows ({size_bytes / 1e3:.1f} KB)", flush=True)
    return {
        "name": name,
        "dataset_id": "ACS20245YR_Table_Shells",
        "url": url,
        "file_kind": "pipe_delimited_txt",
        "filter_applied": f"Table ID in {sorted(wanted_tables)}",
        "relative_path": dest.relative_to(PROJECT_ROOT).as_posix(),
        "size_bytes": size_bytes,
        "row_or_feature_count": count,
        "columns": cols,
        "sha256": sha256_file(dest),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Download raw datasets for NYC Affordability Heatmap.")
    parser.add_argument("--force", action="store_true", help="Re-download files even if already present.")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ACS_DIR.mkdir(parents=True, exist_ok=True)

    direct_jobs = [
        (
            "NYC 2020 Neighborhood Tabulation Areas (NTAs)",
            "9nt8-h7nd",
            "https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson?$limit=5000",
            RAW_DIR / "nyc_2020_ntas.geojson",
            "geojson",
            "Full NYC NTA boundary dataset (262 polygons including non-residential parks/airports/cemeteries)",
        ),
        (
            "NYC 2020 Census Tracts (GeoJSON)",
            "63ge-mke6",
            "https://data.cityofnewyork.us/resource/63ge-mke6.geojson?$limit=5000",
            RAW_DIR / "nyc_2020_census_tracts.geojson",
            "geojson",
            "Full NYC 2020 Census Tracts with official NTA2020 crosswalk fields",
        ),
        (
            "NYC 2020 Census Tracts (CSV Crosswalk)",
            "63ge-mke6",
            "https://data.cityofnewyork.us/resource/63ge-mke6.csv?$limit=5000",
            RAW_DIR / "nyc_2020_census_tracts.csv",
            "csv",
            "Tabular export of 2020 Census Tracts with geoid -> nta2020 mapping",
        ),
        (
            "MTA Subway Stations",
            "39hk-dx4f",
            "https://data.ny.gov/api/views/39hk-dx4f/rows.csv?accessType=DOWNLOAD",
            RAW_DIR / "mta_subway_stations.csv",
            "csv",
            "Full MTA Subway & Staten Island Railway stations export",
        ),
        (
            "NYS Retail Food Stores (Statewide Raw)",
            "9a8c-vfzj",
            "https://data.ny.gov/api/views/9a8c-vfzj/rows.csv?accessType=DOWNLOAD",
            RAW_DIR / "nys_retail_food_stores.csv",
            "csv",
            "Full NY State retail food stores (intentionally unfiltered to preserve NYC county/DBA cleaning work)",
        ),
        (
            "NYC DOHMH Restaurant Inspection Results",
            "43nn-pn8j",
            "https://data.cityofnewyork.us/api/views/43nn-pn8j/rows.csv?accessType=DOWNLOAD",
            RAW_DIR / "nyc_dohmh_restaurant_inspections.csv",
            "csv",
            "Full DOHMH inspection table (multi-row per restaurant/inspection/violation)",
        ),
        (
            "NYS Liquor Authority Active Licenses (Statewide Raw)",
            "9s3h-dpkz",
            "https://data.ny.gov/api/views/9s3h-dpkz/rows.csv?accessType=DOWNLOAD",
            RAW_DIR / "nys_liquor_active_licenses.csv",
            "csv",
            "Full NY State active liquor licenses (intentionally unfiltered for NYC county cleaning)",
        ),
        (
            "NYC Parks Properties",
            "enfh-gkve",
            "https://data.cityofnewyork.us/resource/enfh-gkve.geojson?$limit=5000",
            RAW_DIR / "nyc_parks_properties.geojson",
            "geojson",
            "Full NYC DPR Parks Properties polygons & acreage metadata",
        ),
    ]

    entries: list[dict[str, Any]] = []

    print("=== Step 1/3: Downloading NYC & NY State Open Data ===", flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(download_direct, *job, args.force)
            for job in direct_jobs
        ]
        for fut in as_completed(futures):
            entries.append(fut.result())

    print("\n=== Step 2/3: Streaming US Census 2024 ACS 5-Year Tables (NYC Tracts) ===", flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(download_acs_table_nyc, code, desc, args.force)
            for code, desc in ACS_TABLES.items()
        ]
        futures.append(pool.submit(download_acs_table_shells, args.force))
        for fut in as_completed(futures):
            entries.append(fut.result())

    print("\n=== Step 3/3: Downloading NYC HPD Housing Maintenance Code Violations (2026 YTD) ===", flush=True)
    hpd_entry = download_socrata_monthly_csv(
        name="NYC HPD Housing Maintenance Code Violations (2026 YTD)",
        dataset_id="wvxf-dwi5",
        base_resource_url="https://data.cityofnewyork.us/resource/wvxf-dwi5.csv",
        date_col="inspectiondate",
        year=2026,
        dest=RAW_DIR / "nyc_hpd_violations_2026_ytd.csv",
        month_limit=250_000,
        force=args.force,
    )
    entries.append(hpd_entry)

    entries.sort(key=lambda e: e["relative_path"])
    manifest = {
        "project": "nyc-affordability-heatmap",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_count": len(entries),
        "total_size_bytes": sum(e["size_bytes"] for e in entries),
        "datasets": entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"\nAll {len(entries)} raw datasets ready! Total size: "
        f"{manifest['total_size_bytes'] / 1e6:.2f} MB. Manifest saved to {MANIFEST_PATH.relative_to(PROJECT_ROOT)}."
    )


if __name__ == "__main__":
    main()
