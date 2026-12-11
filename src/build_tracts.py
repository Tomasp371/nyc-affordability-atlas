"""2020 census tract data from local ACS estimates, located facilities and violation events."""
import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from .clean_leisure import park_areas
from .clean_transit import transport_cost
from .geo_utils import FEET, RAW, WEB, locate, polygonal, project_points, ratio


def median_table(table, metric, prefix, top_code, lower_bound, geoids):
    """Decode the 2024 ACS jam values and retain each published 90% margin."""
    path = RAW / "census_acs2024_5yr" / f"acsdt5y2024-{table.lower()}_nyc_tracts.dat"
    raw = pd.read_csv(path, sep="|")
    raw.index = raw.GEO_ID.str.extract(r"^1400000US(\d{11})$", expand=False)
    if not raw.index.is_unique or not geoids.isin(raw.index).all():
        raise ValueError(f"{table} does not match the applied tract crosswalk")
    est = raw.loc[geoids, table + "_E001"]
    moe = raw.loc[geoids, table + "_M001"]
    numeric = (est >= 0) & (moe >= 0)
    bounded = est.eq(top_code) & moe.eq(-333333333)
    missing = est.eq(-666666666) & moe.eq(-222222222)
    if not (numeric | bounded | missing).all():
        raise ValueError(f"Review unrecognized median/annotation in {table}")
    result = pd.DataFrame(index=geoids)
    result[metric] = est.where(numeric)
    result[prefix + "_moe90"] = moe.where(numeric)
    result[prefix + "_status"] = np.select([numeric, bounded], ["estimate", "lower_bound"], default="unavailable")
    result[prefix + "_lower_bound"] = pd.Series(lower_bound, index=geoids).where(bounded)
    return result


def proximity(spine, locations, distance_ft):
    tree = shapely.STRtree(project_points(locations.dropna(subset=["longitude", "latitude"])).array)
    pairs = tree.query(spine.geometry.array, predicate="dwithin", distance=distance_ft)
    return np.bincount(pairs[0], minlength=len(spine))


def build(interim, processed, report):
    spine = gpd.read_file(RAW / "nyc_2020_census_tracts.geojson",
                          columns=["geoid", "ctlabel", "nta2020", "boroname", "ntaname"]).to_crs(FEET)
    spine = spine.set_index("geoid").sort_index()
    tracts = pd.read_parquet(interim / "census_tracts.parquet").sort_index()
    if not spine.index.is_unique or not spine.nta2020.equals(tracts.nta2020):
        raise ValueError("Tract polygons disagree with the reconciled ACS crosswalk")
    keep = ["population", "occupied_housing_units", "renter_occupied_units", "rent_burden_denominator_units",
            "rent_burdened_30pct_plus_units", "vehicle_households", "zero_vehicle_households",
            "workers", "transit_commuters"]
    out = spine.join(tracts[keep], validate="one_to_one")
    out = out.join(median_table("B25064", "median_gross_rent_monthly", "rent", 3501, 3500, spine.index))
    out = out.join(median_table("B19013", "median_household_income", "income", 250001, 250000, spine.index))
    out["pct_rent_burdened_30"] = ratio(out.rent_burdened_30pct_plus_units, out.rent_burden_denominator_units, 100)
    out["est_monthly_transport_usd"] = transport_cost(
        1 - ratio(out.zero_vehicle_households, out.vehicle_households), ratio(out.transit_commuters, out.workers))
    out["subway_complexes_within_05mi"] = proximity(spine, pd.read_parquet(interim / "subway_complexes.parquet"), 2640)
    matched = {}
    for source, col in [("food_stores", "full_supermarkets"), ("restaurants", "restaurants"),
                        ("liquor_venues", "on_premises_licenses")]:
        df = pd.read_parquet(interim / (source + ".parquet"))
        if source == "food_stores":
            df = df.loc[df.is_supermarket].copy()
        keys = locate(df, spine)
        out[col] = keys.value_counts().reindex(out.index, fill_value=0).astype(int)
        matched[col] = (len(df), int(keys.notna().sum()))
        if source == "food_stores":
            # Same located supermarket inventory for counts inside and near a tract.
            out["full_supermarkets_within_025mi"] = proximity(spine, df.loc[keys.notna()], 1320)
    parks, _ = park_areas(spine)
    out = out.join(parks)
    violations = pd.read_csv(RAW / "nyc_hpd_violations_2026_ytd.csv",
                             usecols=["class", "violationstatus", "longitude", "latitude"])
    severe = violations.loc[violations["class"].eq("C") & violations.violationstatus.eq("Open")]
    keys = locate(severe, spine)
    out["hpd_open_class_c_2026"] = keys.value_counts().reindex(out.index, fill_value=0).astype(int)
    matched["hpd_open_class_c_2026"] = (len(severe), int(keys.notna().sum()))
    out["open_class_c_per_1k_renter_units"] = ratio(out.hpd_open_class_c_2026, out.renter_occupied_units, 1000)

    stem = processed / "nyc_tract_affordability"
    out.drop(columns="geometry").reset_index().to_csv(stem.with_suffix(".csv"), index=False)
    web = out.copy()
    geoms = web.geometry.array
    if hasattr(shapely, "coverage_simplify") and shapely.coverage_is_valid(geoms):
        web.geometry = shapely.coverage_simplify(geoms, tolerance=12)
    else:
        web.geometry = web.geometry.simplify(6, preserve_topology=True)
    web = web.to_crs(WEB)
    web.geometry = web.geometry.make_valid().map(polygonal)
    web.reset_index().to_file(stem.with_suffix(".geojson"), driver="GeoJSON", index=False, COORDINATE_PRECISION=7)
    write_audit(out, matched, report)
    return len(out)


def write_audit(out, matched, path):
    rows = ["| Field | Point estimate and MOE | Lower bound only | Unavailable |",
            "|---|---:|---:|---:|"]
    for prefix in ["rent", "income"]:
        s = out[prefix + "_status"].value_counts()
        rows.append(f"| {prefix.title()} | {s['estimate']:,} | {s['lower_bound']:,} | {s['unavailable']:,} |")
    join_rows = ["| Inventory | Before tract join | Inside a tract | Outside or unusable |",
                 "|---|---:|---:|---:|"]
    for source, (total, joined) in matched.items():
        join_rows.append(f"| {source} | {total:,} | {joined:,} | {total-joined:,} |")
    sample = out.loc[out.nta2020.eq("MN0501")].sort_index()
    examples = ["| 11-digit GEOID | Tract | Monthly gross rent | Published 90% MOE |",
                "|---|---|---:|---:|"]
    for code, row in sample.iterrows():
        value = f"\u0024{row.median_gross_rent_monthly:,.0f}" if row.rent_status == "estimate" else (
            f"\u0024{row.rent_lower_bound:,.0f}+" if row.rent_status == "lower_bound" else "Unavailable")
        margin = f"±\u0024{row.rent_moe90:,.0f}" if pd.notna(row.rent_moe90) else "Unavailable"
        examples.append(f"| {code} | {row.ctlabel} | {value} | {margin} |")
    sections = ["# NYC census tract audit", f"""The map contains all {len(out):,} official 2020 city tract polygons
across {out.nta2020.nunique()} NTAs. The parent code and tract label come directly from the NYC boundary file.
Each tract uses its own source records. The city crosswalk excludes the two ACS water tract GEOIDs 36047990100 and
36081990100. Both have zero land area, housing units and population in the [Census tract reference](https://tigerweb.geo.census.gov/tigerwebmain/Files/acs24/tigerweb_acs24_tract_2020_tab20_ny.html). The [CSV](../data/processed/nyc_tract_affordability.csv) and
[GeoJSON](../data/processed/nyc_tract_affordability.geojson) share the 11-digit GEOID key.""",
    "## Check a source row", """Use the [manifest](../data/raw/manifest.json) to locate the frozen source and its SHA-256 digest.
For an ACS row, prepend 1400000US to the tract GEOID. Read B25064_E001 and B25064_M001 for rent or B19013_E001 and
B19013_M001 for household income. They are direct ACS 2020–2024 tract estimates. Rent covers renter-occupied units paying cash rent.
Median household income includes owners. The 90% margin measures sampling uncertainty. Survey rent describes occupied homes during the survey period.""",
    "\n".join(rows),
    """In this extract, rent code 3501 paired with MOE −333333333 means $3,500 or more. Income code 250001 with the
same MOE means $250,000 or more. Columns ending in _lower_bound store these thresholds, and the point estimate and MOE are blank.
The missing pair −666666666 and −222222222 also stays blank. A numeric estimate with MOE exceeding half the estimate is
flagged as a wide margin in the tract popup. This is an atlas display convention. See the Census Bureau's
[2024 jam values](https://www2.census.gov/programs-surveys/acs/tech_docs/jam_values/2024_Jam_Values.xlsx) and
[2020–2024 accuracy documentation](https://www2.census.gov/programs-surveys/acs/tech_docs/accuracy/MultiyearACSAccuracyofData2024.pdf).
The existing neighborhood approximations use weighted tract medians, including the numeric codes at the open-ended thresholds.
Neighborhoods containing them can understate the average of tract medians.""",
    "### Reconciliation example · Midtown South–Flatiron–Union Square", "\n".join(examples),
    "## Budget and uncertainty",
    """The slider applies one annual gross income everywhere. Monthly ceiling = annual income × selected percentage / 1,200.
The tract view compares the ceiling with rent ± its published MOE (floored at $0), adding the tract transport scenario to
both endpoints when selected. If the entire interval fits, the tract is within. If the lower endpoint exceeds the ceiling,
it is above. If the interval crosses the ceiling, either result is plausible. A lower-bound rent can establish an above-ceiling
result. Otherwise its upper end is unknown. Missing rent or a missing required transport denominator produces an unavailable
comparison. These categories use rent sampling error only. The modeled transport term has no published household-cost margin.

Transport uses the project's $700 × share of households with a vehicle (B08201) + $132 × share of workers commuting by
public transit (B08301). B25070 supplies 30%+ rent-burden counts, with Not computed excluded from the denominator. B25003
supplies renter-occupied units. Census counts and derived rates are survey estimates. Small denominators can yield
large or unstable rates. The tract layer publishes individual measures and retains the five-pillar ranking at neighborhood scale.""",
    "## Location-based measures", "\n".join(join_rows),
    """Stores use the existing full-service classifier. Restaurants count one CAMIS each. Social venues count qualifying primary
license IDs. HPD counts open Class C events in the January 1–December 2, 2026 snapshot and divides by B25003 renters for the
per-1,000 rate. All point-in-polygon assignments use original full-resolution tract boundaries and EPSG:2263. A zero count
means zero matched inventory records. It cannot establish absence of unregistered or unmapped activity.

Nearby supermarket counts use mapped full-service stores within 1,320 feet of any part of the tract. Subway access uses
deduplicated station complexes within 2,640 feet of any part. Parks use the same usable-property categories as the
[neighborhood audit](data_quality_audit.md), unioning clipped geometries inside each tract and its 1,320-foot buffer.
Straight-line proximity can cross water or barriers and is non-additive across tracts. Web geometry is simplified only after all joins.
The frozen inputs contain no individual apartment rents, current asking prices or measured grocery basket prices."""]
    path.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
