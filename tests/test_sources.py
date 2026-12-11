"""Independent recalculation from the frozen source files and clean intermediates."""

import hashlib
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from conftest import INTERIM, RAW, ROOT


def same_values(actual, expected):
    """Compare by identifier, including the placement of undefined ratios."""
    expected = expected.reindex(actual.index)
    np.testing.assert_allclose(actual.to_numpy(dtype=float, na_value=np.nan),
                               expected.to_numpy(dtype=float, na_value=np.nan),
                               atol=1e-6, rtol=1e-6, equal_nan=True, err_msg=actual.name)


def test_immutable_input_manifest():
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["datasets"]) == 18
    for row in manifest["datasets"]:
        path = ROOT / row["relative_path"]
        assert path.stat().st_size == row["size_bytes"]
        with path.open("rb") as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        assert digest.hexdigest() == row["sha256"], row["relative_path"]


@pytest.fixture(scope="module")
def tracts():
    crosswalk = pd.read_csv(RAW / "nyc_2020_census_tracts.csv", usecols=["geoid", "nta2020"],
                            dtype=str).set_index("geoid")
    assert crosswalk.index.is_unique
    tables = []
    for file in sorted((RAW / "census_acs2024_5yr").glob("*.dat")):
        data = pd.read_csv(file, sep="|", usecols=lambda c: c == "GEO_ID" or "_E" in c)
        data.index = data.pop("GEO_ID").str.extract(r"^1400000US(\d{11})$", expand=False)
        assert data.index.is_unique and data.index.notna().all()
        assert set(data.index) - set(crosswalk.index) == {"36047990100", "36081990100"}
        assert crosswalk.index.isin(data.index).all()
        tables.append(data.mask(data <= -222222222))
    assert len(tables) == 8
    return crosswalk.join(pd.concat(tables, axis=1), validate="one_to_one")


def test_acs_additive_counts_and_rates(mart, tracts):
    sums = tracts.groupby("nta2020").sum(min_count=1)
    totals = {
        "population": sums.B01003_E001,
        "occupied_housing_units": sums.B25003_E001,
        "owner_occupied_units": sums.B25003_E002,
        "renter_occupied_units": sums.B25003_E003,
        "rent_burden_denominator_units": sums.B25070_E001 - sums.B25070_E011,
        "rent_burdened_30pct_plus_units": sums[[f"B25070_E{i:03}" for i in range(7, 11)]].sum(axis=1),
        "severely_burdened_50pct_plus_units": sums.B25070_E010,
    }
    for name, values in totals.items():
        same_values(mart[name], values)
    burden_base = totals["rent_burden_denominator_units"].replace(0, np.nan)
    ratios = {
        "pct_rent_burdened_30": totals["rent_burdened_30pct_plus_units"] / burden_base,
        "pct_severely_burdened_50": sums.B25070_E010 / burden_base,
        "pct_zero_vehicle_households": sums.B08201_E002 / sums.B08201_E001.replace(0, np.nan),
        "pct_car_commuters": (sums.B08301_E003 + sums.B08301_E004) / sums.B08301_E001.replace(0, np.nan),
        "pct_transit_commuters": sums.B08301_E010 / sums.B08301_E001.replace(0, np.nan),
    }
    for name, ratio in ratios.items():
        same_values(mart[name], 100 * ratio)
    midpoints = [2, 7, 12, 17, 22, 27, 32, 37, 42, 52, 74.5, 105]
    travel = sums[[f"B08303_E{i:03}" for i in range(2, 14)]]
    minutes = travel.mul(midpoints, axis="columns").sum(axis=1)
    same_values(mart["est_mean_commute_minutes"], minutes / sums.B08303_E001.replace(0, np.nan))
    modeled = 700 * (1 - ratios["pct_zero_vehicle_households"]) + 132 * ratios["pct_transit_commuters"]
    same_values(mart["est_monthly_transport_usd"], modeled)


@pytest.mark.parametrize("value,weight,name", [
    ("B19013_E001", "B25003_E001", "median_household_income"),
    ("B25064_E001", "B25003_E003", "median_gross_rent_monthly"),
])
def test_tract_weighted_medians(mart, tracts, value, weight, name):
    valid = tracts.loc[tracts[value].notna() & tracts[weight].gt(0)]
    weighted_sum = valid[value].mul(valid[weight]).groupby(valid["nta2020"]).sum()
    weighted_mean = weighted_sum / valid.groupby("nta2020")[weight].sum()
    same_values(mart[name], weighted_mean)
    expected_ratio = mart.median_gross_rent_monthly * 1200 / mart.median_household_income
    same_values(mart["rent_to_income_pct"], expected_ratio)


def test_one_restaurant_per_camis_and_latest_valid_inspection(mart):
    source = pd.read_csv(RAW / "nyc_dohmh_restaurant_inspections.csv",
                         usecols=["CAMIS", "INSPECTION DATE", "GRADE"], dtype={"CAMIS": str})
    dates = pd.to_datetime(source["INSPECTION DATE"].mask(source["INSPECTION DATE"] == "01/01/1900"),
                           format="%m/%d/%Y", errors="raise")
    latest = dates.groupby(source["CAMIS"]).max().sort_index()
    cleaned = pd.read_parquet(INTERIM / "restaurants.parquet").copy()
    cleaned["camis"] = cleaned["camis"].astype(str)
    cleaned = cleaned.set_index("camis").sort_index()
    assert cleaned.index.is_unique
    assert len(cleaned) == len(latest) == 31509
    assert cleaned.index.tolist() == latest.index.tolist()
    actual_dates = pd.to_datetime(cleaned["inspection_date"])
    assert actual_dates.eq(latest).fillna(False).where(latest.notna(), actual_dates.isna()).all()
    assert cleaned["never_inspected"].eq(latest.isna()).all()
    assert cleaned.loc[cleaned["never_inspected"], "grade"].isna().all()
    # The frozen source has no CAMIS with two conflicting final letters on the
    # latest inspection date, even where that date has several violation rows.
    final_letters = ["A", "B", "C"]
    graded = source[dates.eq(source["CAMIS"].map(latest)) & source.GRADE.isin(final_letters)]
    latest_letters = graded.drop_duplicates(["CAMIS", "GRADE"]).set_index("CAMIS")
    assert latest_letters.index.is_unique
    assert cleaned.loc[latest_letters.index, "grade"].eq(latest_letters.GRADE).all()
    assigned = cleaned.groupby("nta2020").size().reindex(mart.index, fill_value=0)
    same_values(mart["restaurants_per_1k_pop"], 1000 * assigned / mart.population.replace(0, np.nan))
    by_nta = cleaned[cleaned.grade.isin(final_letters)].groupby("nta2020").grade
    same_values(mart["pct_grade_a_restaurants"], 100 * by_nta.apply(lambda x: x.eq("A").mean()))
    def diversity(labels):
        p = labels.value_counts(normalize=True)
        return -(p * np.log(p)).sum()
    cuisine = cleaned.dropna(subset=["cuisine"]).groupby("nta2020").cuisine
    same_values(mart["cuisine_diversity_shannon"], cuisine.apply(diversity))


def test_subway_complex_routes_and_half_mile_access(mart):
    raw = pd.read_csv(RAW / "mta_subway_stations.csv", dtype={"Complex ID": str})
    expected = raw.groupby("Complex ID")["Daytime Routes"].apply(
        lambda routes: set(" ".join(routes.dropna()).split())
    )
    cleaned = pd.read_parquet(INTERIM / "subway_complexes.parquet")
    cleaned["complex_id"] = cleaned["complex_id"].astype(str)
    actual = cleaned.set_index("complex_id")["daytime_routes"]
    assert actual.index.is_unique
    assert len(actual) == len(expected) == 445
    assert actual.str.split().map(set).to_dict() == expected.to_dict()
    stations = raw.groupby("Complex ID")[["GTFS Longitude", "GTFS Latitude"]].median()
    points = gpd.GeoSeries(gpd.points_from_xy(stations["GTFS Longitude"], stations["GTFS Latitude"]),
                           crs=4326).to_crs(2263)
    ntas = gpd.read_file(RAW / "nyc_2020_ntas.geojson").set_index("nta2020").to_crs(2263)
    for code in ["MN0702", "BK0602", "SI0304", "BX0101", "QN0101"]:
        distance = points.distance(ntas.at[code, "geometry"])
        assert mart.at[code, "subway_complexes_within_05mi"] == distance.le(2640).sum()
        assert mart.at[code, "nearest_complex_miles"] == pytest.approx(distance.min() / 5280, abs=1e-6)


def test_hpd_spatial_assignment_and_severity(mart):
    cols = ["buildingid", "class", "violationstatus", "rentimpairing", "latitude", "longitude"]
    rows = pd.read_csv(RAW / "nyc_hpd_violations_2026_ytd.csv", usecols=cols)
    # Reconstruct assignment from original coordinates and original polygons. Reusing
    # repeated coordinates is equivalent to joining each of the individual violations.
    xy = ["longitude", "latitude"]
    locations = rows[xy].dropna().drop_duplicates()
    points = gpd.GeoDataFrame(locations, geometry=gpd.points_from_xy(*[locations[k] for k in xy]), crs=4326)
    nta = gpd.read_file(RAW / "nyc_2020_ntas.geojson")[["nta2020", "geometry"]]
    match = points.sjoin(nta, predicate="within")[xy + ["nta2020"]]
    assert not match.duplicated(xy).any(), "A point mapped to multiple NTAs"
    joined = rows.merge(match, on=xy, how="inner", validate="many_to_one")
    assert .99 < len(joined) / len(rows) <= 1
    assert mart["hpd_total_violations_2026"].sum() == len(joined)
    opened = joined["violationstatus"].eq("Open")
    class_c = opened & joined["class"].eq("C")
    subsets = {
        "hpd_total_violations_2026": joined,
        "hpd_open_violations_2026": joined[opened],
        "hpd_open_class_c_2026": joined[class_c],
        "hpd_open_class_b_2026": joined[opened & joined["class"].eq("B")],
        "hpd_rent_impairing_open_2026": joined[opened & joined["rentimpairing"].eq("Y")],
    }
    for field, subset in subsets.items():
        same_values(mart[field], subset.groupby("nta2020").size().reindex(mart.index, fill_value=0))
    buildings = joined[class_c].groupby("nta2020")["buildingid"].nunique()
    same_values(mart["hpd_distinct_buildings_with_open_c"], buildings.reindex(mart.index, fill_value=0))
    same_values(mart["open_class_c_per_1k_renter_units"],
                1000 * mart.hpd_open_class_c_2026 / mart.renter_occupied_units.replace(0, np.nan))
