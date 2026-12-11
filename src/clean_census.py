"""Verify Census estimate definitions, then aggregate tracts using the correct universe."""
import geopandas as gpd
import pandas as pd

from .geo_utils import RAW, ratio

# Labels and indentation uniquely identify estimates even where a shell repeats labels.
FIELDS = {
    "B01003": {"population": (0, "Total")},
    "B19013": {"income": (0, "Median household income in the past 12 months (in 2024 inflation-adjusted dollars)")},
    "B25064": {"rent": (0, "Median gross rent")},
    "B25003": {"occupied_housing_units": (0, "Total:"), "owner_occupied_units": (1, "Owner occupied"),
               "renter_occupied_units": (1, "Renter occupied")},
    "B25070": {"burden_total": (0, "Total:"), "burden_not_computed": (1, "Not computed"),
               "burden_30_34": (1, "30.0 to 34.9 percent"), "burden_35_39": (1, "35.0 to 39.9 percent"),
               "burden_40_49": (1, "40.0 to 49.9 percent"),
               "severely_burdened_50pct_plus_units": (1, "50.0 percent or more")},
    "B08201": {"vehicle_households": (0, "Total:"), "zero_vehicle_households": (1, "No vehicle available")},
    "B08301": {"workers": (0, "Total:"), "drove_alone": (2, "Drove alone"), "carpooled": (2, "Carpooled:"),
               "transit_commuters": (1, "Public transportation:"), "worked_from_home": (1, "Worked from home")},
    "B08303": {"timed_commuters": (0, "Total:")},
}
BRACKETS = {"Less than 5 minutes": 2, "5 to 9 minutes": 7, "10 to 14 minutes": 12,
            "15 to 19 minutes": 17, "20 to 24 minutes": 22, "25 to 29 minutes": 27,
            "30 to 34 minutes": 32, "35 to 39 minutes": 37, "40 to 44 minutes": 42,
            "45 to 59 minutes": 52, "60 to 89 minutes": 74.5, "90 or more minutes": 105}


def load_estimates():
    base = RAW / "census_acs2024_5yr"
    shells = pd.read_csv(base / "ACS20245YR_Table_Shells_filtered.txt", sep="|")
    tables, sentinel_counts = [], {}
    for table, fields in FIELDS.items():
        shell = shells[shells["Table ID"].eq(table)].set_index(["Indent", "Label"])
        selected = fields.copy()
        if table == "B08303":
            selected.update({f"travel_bin_{i}": (1, label) for i, label in enumerate(BRACKETS)})
        names = {}
        for name, signature in selected.items():
            identifier = shell.loc[[signature], "Unique ID"].item()
            names[identifier.replace("_", "_E")] = name
        df = pd.read_csv(base / f"acsdt5y2024-{table.lower()}_nyc_tracts.dat", sep="|",
                         usecols=["GEO_ID", *names], dtype={"GEO_ID": str})
        geoid = df.pop("GEO_ID").str.extract(r"^1400000US(\d{11})$", expand=False)
        if geoid.isna().any() or geoid.duplicated().any():
            raise ValueError(f"Invalid tract keys in {table}")
        df.index = pd.Index(geoid, name="geoid")
        invalid = df.le(-222222222)
        sentinel_counts[table] = int(invalid.sum().sum())
        df = df.mask(invalid).rename(columns=names).sort_index()
        if tables and not df.index.equals(tables[0].index):
            raise ValueError(f"Tract coverage differs in {table}")
        tables.append(df)
    return pd.concat(tables, axis=1), sentinel_counts


def clean(spine, interim):
    tracts, sentinels = load_estimates()
    cross = pd.read_csv(RAW / "nyc_2020_census_tracts.csv", usecols=["geoid", "nta2020"],
                        dtype=str).set_index("geoid")
    boundaries = gpd.read_file(RAW / "nyc_2020_census_tracts.geojson", columns=["geoid", "nta2020"],
                               ignore_geometry=True).set_index("geoid")
    if any(not idx.is_unique or idx.hasnans for idx in [cross.index, boundaries.index]):
        raise ValueError("Missing or duplicate city tract key")
    if not boundaries.nta2020.sort_index().equals(cross.nta2020.sort_index()):
        raise ValueError("CSV and geographic tract crosswalks disagree")
    if len(cross.index.difference(tracts.index)) or not cross.nta2020.isin(spine.index).all():
        raise ValueError("Uncovered tract or NTA in city crosswalk")
    extras = tracts.index.difference(cross.index).tolist()
    merged = cross.join(tracts, validate="one_to_one")
    merged["rent_burden_denominator_units"] = merged.burden_total - merged.burden_not_computed
    merged["rent_burdened_30pct_plus_units"] = merged[["burden_30_34", "burden_35_39", "burden_40_49",
                                                      "severely_burdened_50pct_plus_units"]].sum(axis=1, min_count=4)
    merged.to_parquet(interim / "census_tracts.parquet")
    nta = merged.drop(columns=["income", "rent"]).groupby("nta2020").sum(min_count=1)
    for value, weight, name in [("income", "occupied_housing_units", "median_household_income"),
                                ("rent", "renter_occupied_units", "median_gross_rent_monthly")]:
        weights = merged[weight].where(merged[value].notna())
        weighted_total = (merged[value] * weights).groupby(merged.nta2020).sum(min_count=1)
        nta[name] = ratio(weighted_total, weights.groupby(merged.nta2020).sum(min_count=1))
    nta["rent_to_income_pct"] = ratio(nta.median_gross_rent_monthly * 12, nta.median_household_income, 100)
    for field, source in [("pct_rent_burdened_30", "rent_burdened_30pct_plus_units"),
                          ("pct_severely_burdened_50", "severely_burdened_50pct_plus_units")]:
        nta[field] = ratio(nta[source], nta.rent_burden_denominator_units, 100)
    nta["pct_zero_vehicle_households"] = ratio(nta.zero_vehicle_households, nta.vehicle_households, 100)
    nta["pct_car_commuters"] = ratio(nta.drove_alone + nta.carpooled, nta.workers, 100)
    nta["pct_transit_commuters"] = ratio(nta.transit_commuters, nta.workers, 100)
    minutes = sum(nta[f"travel_bin_{i}"] * midpoint for i, midpoint in enumerate(BRACKETS.values()))
    nta["est_mean_commute_minutes"] = ratio(minutes, nta.timed_commuters)
    return nta, {"tracts": len(tracts), "matched": len(merged), "extras": extras, "sentinels": sentinels}
