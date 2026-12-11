"""Resolve restaurant inspections, primary social-venue licenses and usable park area."""
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely

from .geo_utils import (RAW, FEET, SQFT_PER_ACRE, counts, geo_counts, locate, parse_wkt,
                        polygonal, ratio, read_counties, valid_coords)

PRIMARY_LICENSES = {
    "0111", "0138", "0186", "0240", "0243", "0246", "0249", "0267", "0270", "0272",
    "0340", "0343", "0346", "0349", "0370", "0372", "0373", "0376", "0388", "0391",
    "0409", "0415", "0416", "0417", "0425",
}
PARK_CATEGORIES = {"Flagship Park", "Community Park", "Neighborhood Park", "Nature Area",
                   "Garden", "Playground", "Jointly Operated Playground", "Recreational Field/Courts",
                   "Waterfront Facility", "Historic House Park"}


def restaurants(spine, census, interim):
    fields = {"CAMIS": "camis", "DBA": "dba", "BORO": "borough", "CUISINE DESCRIPTION": "cuisine",
              "INSPECTION DATE": "inspection_date", "GRADE": "grade", "GRADE DATE": "grade_date",
              "SCORE": "score", "Latitude": "latitude", "Longitude": "longitude"}
    df = pd.read_csv(RAW / "nyc_dohmh_restaurant_inspections.csv", usecols=fields.keys(),
                     dtype={"CAMIS": str}).rename(columns=fields)
    raw_count = len(df)
    dates = pd.to_datetime(df.inspection_date, format="%m/%d/%Y", errors="coerce")
    placeholder = dates.eq(pd.Timestamp("1900-01-01"))
    df["inspection_date"] = dates.mask(placeholder)
    df["grade_date"] = pd.to_datetime(df.grade_date, format="%m/%d/%Y", errors="coerce")
    df["grade_date"] = df.grade_date.mask(df.grade_date.eq(pd.Timestamp("1900-01-01")))
    df["letter"] = df.grade.isin(["A", "B", "C"])
    df["known_score"] = df.score.notna()
    df["valid_coords"] = valid_coords(df)
    # Break same-date ties using letter-grade evidence, grade date, score and valid geography.
    # Stable source order resolves any remaining tie across repeated violation lines.
    order = ["camis", "inspection_date", "letter", "grade_date", "known_score", "valid_coords"]
    unique = df.sort_values(order, na_position="first", kind="stable").drop_duplicates("camis", keep="last").copy()
    unique["never_inspected"] = unique.inspection_date.isna()
    unique.loc[unique.never_inspected, ["score", "grade", "grade_date"]] = [np.nan, None, pd.NaT]
    unique["graded"] = unique.grade.isin(["A", "B", "C"])
    unique["grade_a"] = unique.grade.eq("A")
    unique["unknown_borough"] = unique.borough.isna() | unique.borough.eq("0")
    unique["cuisine"] = unique.cuisine.str.strip().str.casefold().str.replace(r"\s+", " ", regex=True)
    unique["nta2020"] = locate(unique, spine)
    unique.drop(columns=["known_score", "letter"]).to_parquet(interim / "restaurants.parquet", index=False)
    nta = counts(unique, spine, restaurants=("camis", "size"), graded_restaurants=("graded", "sum"),
                 grade_a_restaurants=("grade_a", "sum"), never_inspected_restaurants=("never_inspected", "sum"))
    nta["restaurants_per_1k_pop"] = ratio(nta.restaurants, census.population, 1000)
    nta["pct_grade_a_restaurants"] = ratio(nta.grade_a_restaurants, nta.graded_restaurants, 100)
    freq = unique.groupby(["nta2020", "cuisine"]).size()
    p = freq.div(freq.groupby(level=0).transform("sum"))
    entropy = -(p * np.log(p)).groupby(level=0).sum()
    # With no observed cuisine the diversity statistic is undefined.
    nta["cuisine_diversity_shannon"] = entropy.reindex(nta.index).abs()
    return nta, {"rows": raw_count, "entities": len(unique), "placeholders": int(placeholder.sum()),
                 "unknown_borough": int(unique.unknown_borough.sum()), "raw_unknown_borough": int(df.borough.eq("0").sum()),
                 "raw_missing_grades": int(df.grade.isna().sum()), "graded": int(unique.graded.sum()),
                 "never_inspected": int(unique.never_inspected.sum()), **geo_counts(unique)}


def liquor(spine, census, interim):
    df, total = read_counties("nys_liquor_active_licenses.csv", "Premises County")
    df = parse_wkt(df)
    venues = df.loc[df.Class.isin(PRIMARY_LICENSES)].copy()
    eligible = len(venues)
    venues = venues.rename(columns={"License Permit ID": "license_permit_id", "Class": "license_class",
                                   "Description": "description", "Actual Address Of Premises": "address"})
    venues["nta2020"] = locate(venues, spine)
    # Secondary bars within a venue are excluded using class. Distinct license holders at the
    # same address may operate separate venues. Count one primary permit per license ID.
    venues = venues.drop_duplicates("license_permit_id")
    cols = ["license_permit_id", "license_class", "description", "borough", "address",
            "longitude", "latitude", "nta2020"]
    venues[cols].to_parquet(interim / "liquor_venues.parquet", index=False)
    nta = counts(venues, spine, on_premises_licenses=("license_permit_id", "size"))
    nta["on_premises_bars_per_1k_pop"] = ratio(nta.on_premises_licenses, census.population, 1000)
    return nta, {"rows": total, "nyc": len(df), "nyc_invalid_coords": int((~valid_coords(df)).sum()),
                 "eligible": eligible, "entities": len(venues),
                 "classes": venues.groupby("license_class").description.first().to_dict(), **geo_counts(venues)}


def park_areas(spine):
    raw = gpd.read_file(RAW / "nyc_parks_properties.geojson").to_crs(FEET)
    use = raw.loc[raw.typecategory.isin(PARK_CATEGORIES)].copy()
    geom = use.geometry.make_valid().map(polygonal).array
    tree = shapely.STRtree(geom)

    def covered_acres(boundary):
        candidates = tree.query(boundary, predicate="intersects")
        clipped = shapely.intersection(geom.take(candidates), boundary, grid_size=0.01)
        # Shared properties and overlapping designation boundaries contribute area once.
        return shapely.area(shapely.union_all(clipped, grid_size=0.01)) / SQFT_PER_ACRE

    nta = pd.DataFrame(index=spine.index)
    nta["usable_park_acres_inside"] = spine.geometry.map(covered_acres)
    nta["usable_park_acres_within_025mi"] = spine.geometry.buffer(1320).map(covered_acres)
    return nta, {"rows": len(raw), "included": len(use), "include": sorted(PARK_CATEGORIES),
                 "exclude": sorted(set(raw.typecategory.dropna()) - PARK_CATEGORIES)}


def parks(spine, census, interim):
    nta, stats = park_areas(spine)
    nta["park_acres_per_1k_pop"] = ratio(nta.usable_park_acres_within_025mi, census.population, 1000)
    nta.to_parquet(interim / "parks.parquet")
    return nta, stats
