"""Reconstruct tract measures from the 2024 ACS and full-resolution city boundaries."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import shapely


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
EXPORT = ROOT / "data" / "processed" / "nyc_tract_affordability"
FLAGS = {
    "rent": ("B25064", "median_gross_rent_monthly", 3500, (2091, 94, 140)),
    "income": ("B19013", "median_household_income", 250000, (2186, 13, 126)),
}
# Includes all boroughs and two open-ended Manhattan observations.
SAMPLES = ["36005002800", "36047002000", "36061001502", "36081001901", "36085003900",
           "36061004002", "36061013601"]


@pytest.fixture(scope="module")
def city():
    return gpd.read_file(RAW / "nyc_2020_census_tracts.geojson").set_index("geoid").sort_index()


@pytest.fixture(scope="module")
def result():
    return pd.read_csv(EXPORT.with_suffix(".csv"), dtype={"geoid": str, "ctlabel": str}).set_index(
        "geoid").sort_index()


@pytest.fixture(scope="module")
def acs(city):
    data = []
    for path in sorted((RAW / "census_acs2024_5yr").glob("*.dat")):
        estimates = pd.read_csv(path, sep="|")
        keys = estimates.pop("GEO_ID").str.extract(r"^1400000US(\d{11})$", expand=False)
        assert keys.is_unique and keys.notna().all()
        estimates.index = keys
        assert set(keys) - set(city.index) == {"36047990100", "36081990100"}
        assert city.index.isin(keys).all()
        data.append(estimates.reindex(city.index))
    return pd.concat(data, axis=1)


def check_numeric(actual, expected):
    np.testing.assert_allclose(actual.astype(float), expected.reindex(actual.index).astype(float),
                               rtol=1e-6, atol=1e-6, equal_nan=True, err_msg=actual.name)


def test_tract_geographies_and_format_parity(city, result):
    assert len(result) == len(city) == 2325
    assert result.index.is_unique and result.index.str.fullmatch(r"\d{11}").all()
    assert result.index.equals(city.index)
    geo = gpd.read_file(EXPORT.with_suffix(".geojson")).set_index("geoid").sort_index()
    assert geo.crs.to_epsg() == 4326 and geo.geometry.is_valid.all()
    assert geo.geometry.notna().all() and not geo.geometry.is_empty.any()
    assert geo.geom_type.isin(["Polygon", "MultiPolygon"]).all()
    assert geo.index.equals(city.index)
    for name in ["nta2020", "ctlabel", "boroname", "ntaname"]:
        assert result[name].astype(str).equals(city[name].astype(str)), name
    # If geometry and attributes are independently sorted, a plausible-looking
    # map can silently attach measurements to the wrong tract.
    original = city.loc[SAMPLES].to_crs(2263)
    delivered = geo.loc[SAMPLES].to_crs(2263)
    shared = original.geometry.intersection(delivered.geometry).area
    assert shared.div(original.geometry.area).gt(.95).all()
    assert shared.div(delivered.geometry.area).gt(.95).all()
    for name in result:
        assert name in geo, name
        if pd.api.types.is_numeric_dtype(result[name]):
            check_numeric(geo[name], result[name])
        else:
            pd.testing.assert_series_equal(geo[name].astype("string"), result[name].astype("string"),
                                           check_names=False)


@pytest.mark.parametrize("kind", ["rent", "income"])
def test_acs_tract_median_status_bounds_and_90pct_moe(kind, acs, result):
    # The official 2024 ACS Jam Values workbook defines upper-bound codes 3501
    # and 250001. A -333333333 MOE identifies an open-ended median interval.
    table, field, floor, expected_counts = FLAGS[kind]
    value = acs[f"{table}_E001"]
    moe = acs[f"{table}_M001"]
    bounded = value.eq(floor + 1)
    unavailable = value.eq(-666666666)
    exact = ~(bounded | unavailable)
    assert (exact.sum(), bounded.sum(), unavailable.sum()) == expected_counts
    assert moe[bounded].eq(-333333333).all()
    assert moe[unavailable].eq(-222222222).all()
    assert moe[exact].ge(0).all()
    # No low-end censoring in either measure in the supplied city snapshot.
    assert value[exact].min() > (99 if kind == "rent" else 2499)
    label = pd.Series(np.select([bounded, unavailable], ["lower_bound", "unavailable"],
                                default="estimate"), index=value.index)
    assert result[f"{kind}_status"].eq(label).all()
    check_numeric(result[field], value.where(exact))
    check_numeric(result[f"{kind}_moe90"], moe.where(exact))
    check_numeric(result[f"{kind}_lower_bound"], pd.Series(float(floor), index=value.index).where(bounded))


def test_tract_counts_burden_and_transport(acs, result):
    burden_base = acs.B25070_E001 - acs.B25070_E011
    burdened = acs[[f"B25070_E{i:03}" for i in range(7, 11)]].sum(axis=1)
    owns_vehicle = 1 - acs.B08201_E002 / acs.B08201_E001.replace(0, np.nan)
    transit_share = acs.B08301_E010 / acs.B08301_E001.replace(0, np.nan)
    expected = {
        "population": acs.B01003_E001,
        "renter_occupied_units": acs.B25003_E003,
        "rent_burden_denominator_units": burden_base,
        "pct_rent_burdened_30": 100 * burdened / burden_base.replace(0, np.nan),
        "est_monthly_transport_usd": 700 * owns_vehicle + 132 * transit_share,
        "open_class_c_per_1k_renter_units":
            1000 * result.hpd_open_class_c_2026 / acs.B25003_E003.replace(0, np.nan),
    }
    for name, values in expected.items():
        check_numeric(result[name], values)


def counts_by_tract(geometries, city):
    valid = geometries.notna() & ~geometries.is_empty
    locations = gpd.GeoDataFrame(geometry=geometries[valid], crs=4326)
    hit = locations.sjoin(city[["geometry"]], predicate="within")
    assert hit.index.is_unique
    return hit.groupby("geoid").size().reindex(city.index, fill_value=0)


def source_points(rows):
    return gpd.GeoSeries(gpd.points_from_xy(rows.iloc[:, 0], rows.iloc[:, 1]), crs=4326).where(
        rows.reset_index(drop=True).notna().all(axis=1)
    )


def test_tract_point_counts(city, result):
    hpd = pd.read_csv(RAW / "nyc_hpd_violations_2026_ytd.csv",
                      usecols=["violationstatus", "class", "longitude", "latitude"])
    hazards = hpd[hpd.violationstatus.eq("Open") & hpd["class"].eq("C")]
    check_numeric(result.hpd_open_class_c_2026,
                  counts_by_tract(source_points(hazards[["longitude", "latitude"]]), city))

    inspections = pd.read_csv(RAW / "nyc_dohmh_restaurant_inspections.csv",
                              usecols=["CAMIS", "Longitude", "Latitude"]).drop_duplicates()
    # In this snapshot each CAMIS has exactly one distinct coordinate pair.
    assert inspections.CAMIS.is_unique
    check_numeric(result.restaurants,
                  counts_by_tract(source_points(inspections[["Longitude", "Latitude"]]), city))

    stores = pd.read_csv(RAW / "nys_retail_food_stores.csv", usecols=["License Number", "Georeference"],
                         dtype=str)
    liquor = pd.read_csv(RAW / "nys_liquor_active_licenses.csv",
                         usecols=["License Permit ID", "Georeference"], dtype=str)
    # The NTA source tests already exercise classification. Reuse only the accepted
    # entity IDs and obtain the original coordinates independently for the new join.
    clean_food = pd.read_parquet(ROOT / "data/interim/food_stores.parquet")
    clean_liquor = pd.read_parquet(ROOT / "data/interim/liquor_venues.parquet")
    sources = [
        ("full_supermarkets", stores, "License Number", clean_food.loc[clean_food.is_supermarket, "license_number"]),
        ("on_premises_licenses", liquor, "License Permit ID", clean_liquor.license_permit_id),
    ]
    for field, registry, key, ids in sources:
        selected = registry[registry[key].isin(ids.astype(str))].drop_duplicates(key)
        assert len(selected) == ids.nunique()
        wkt = selected.Georeference.reset_index(drop=True)
        points = gpd.GeoSeries.from_wkt(wkt, crs=4326, on_invalid="ignore")
        check_numeric(result[field], counts_by_tract(points, city))
        if field == "full_supermarkets":
            locations = gpd.GeoDataFrame(geometry=points.dropna(), crs=4326)
            mapped = locations.sjoin(city[["geometry"]], predicate="within").to_crs(2263)
            for geoid, boundary in city.loc[SAMPLES].to_crs(2263).geometry.items():
                nearby = mapped.geometry.distance(boundary).le(1320).sum()
                assert result.at[geoid, "full_supermarkets_within_025mi"] == nearby


def test_tract_transit_and_buffered_park_access(city, result):
    sample = city.loc[SAMPLES].to_crs(2263)
    stations = pd.read_csv(RAW / "mta_subway_stations.csv")
    complexes = stations.groupby("Complex ID")[["GTFS Longitude", "GTFS Latitude"]].median()
    points = source_points(complexes).to_crs(2263)
    parks = gpd.read_file(RAW / "nyc_parks_properties.geojson").to_crs(2263)
    categories = {"Flagship Park", "Community Park", "Neighborhood Park", "Nature Area",
                  "Garden", "Playground", "Jointly Operated Playground", "Recreational Field/Courts",
                  "Waterfront Facility", "Historic House Park"}
    usable = parks.loc[parks.typecategory.isin(categories)].geometry.make_valid()
    for geoid, boundary in sample.geometry.items():
        assert result.at[geoid, "subway_complexes_within_05mi"] == points.distance(boundary).le(2640).sum()
        footprint = boundary.buffer(1320)
        touches = usable[usable.intersects(footprint)]
        acres = shapely.union_all(touches.intersection(footprint)).area / 43560
        assert result.at[geoid, "usable_park_acres_within_025mi"] == pytest.approx(acres, abs=.02)
