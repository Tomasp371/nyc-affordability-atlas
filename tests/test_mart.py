"""Contract shared by the map and the three analytical exports."""

import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from conftest import OUTPUT, RAW


WEIGHTS = {
    "housing_score": .40,
    "transport_score": .20,
    "grocery_score": .15,
    "leisure_score": .10,
    "housing_quality_score": .15,
}


def test_nta_spine_and_eligibility(mart):
    shapes = json.loads((RAW / "nyc_2020_ntas.geojson").read_text(encoding="utf-8"))
    residential = {
        feature["properties"]["nta2020"]: feature["properties"]["ntatype"] == "0"
        for feature in shapes["features"]
    }
    assert len(mart) == len(residential) == 262
    assert mart.index.is_unique and mart.index.notna().all()
    assert mart["is_residential"].to_dict() == residential
    assert mart["is_residential"].sum() == 197
    selected = mart.loc[mart["is_eligible"]]
    assert len(selected) > 0
    assert selected["is_residential"].all()
    assert (selected["population"] >= 1000).all()
    assert selected[["median_gross_rent_monthly", "median_household_income"]].gt(0).all().all()
    scored = [*WEIGHTS, "true_affordability_index", "true_affordability_rank",
              "rent_only_rank", "rank_shift_vs_rent_only"]
    assert selected[scored].notna().all().all()
    assert mart.loc[~mart["is_eligible"], scored].isna().all().all()


def test_schema_value_domains(mart):
    assert all(re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", col) for col in mart)
    numeric = mart.select_dtypes("number")
    assert not numeric.le(-222222222).any().any()
    assert not np.isinf(numeric.to_numpy(dtype=float, na_value=np.nan)).any()
    bounded = [c for c in mart if c.startswith("pct_") or c.endswith(("_pct", "_score"))]
    for c in [*bounded, "true_affordability_index"]:
        assert mart[c].dropna().between(0, 100).all(), c
    for c in numeric:
        if any(word in c for word in ("longitude", "latitude", "rank_shift", "rank_delta")):
            continue
        assert numeric[c].dropna().ge(0).all(), c


@pytest.mark.parametrize("ext", [".csv", ".geojson"])
def test_export_round_trip(mart, ext):
    # Use the parquet schema for textual identifiers such as zero-padded codes.
    string_cols = {c: str for c in mart if pd.api.types.is_string_dtype(mart[c].dtype)}
    if ext == ".csv":
        other = pd.read_csv(OUTPUT.with_suffix(ext), dtype=string_cols).set_index("nta2020")
    else:
        geo = gpd.read_file(OUTPUT.with_suffix(ext))
        assert geo.crs.to_epsg() == 4326
        assert geo.geometry.notna().all() and geo.is_valid.all() and not geo.is_empty.any()
        assert geo.geom_type.isin(["Polygon", "MultiPolygon"]).all()
        x0, y0, x1, y1 = geo.total_bounds
        assert -74.4 < x0 < x1 < -73.6 and 40.4 < y0 < y1 < 41
        other = geo.drop(columns="geometry").set_index("nta2020")
    other = other.sort_index()
    expected = mart.drop(columns="geometry", errors="ignore")
    assert set(other.columns) == set(expected.columns)
    pd.testing.assert_index_equal(other.index, expected.index, check_order=True)
    for c in expected:
        if pd.api.types.is_numeric_dtype(expected[c].dtype):
            np.testing.assert_allclose(
                other[c].to_numpy(dtype=float, na_value=np.nan),
                expected[c].to_numpy(dtype=float, na_value=np.nan),
                rtol=1e-6, atol=1e-6, equal_nan=True, err_msg=c,
            )
        else:
            pd.testing.assert_series_equal(
                other[c].astype("string"), expected[c].astype("string"), check_names=False
            )


def test_weighted_composite_and_both_rankings(mart):
    eligible = mart[mart["is_eligible"]]
    expected = sum(eligible[k] * weight for k, weight in WEIGHTS.items())
    np.testing.assert_allclose(eligible["true_affordability_index"], expected, atol=1e-6)
    assert eligible.sort_values("true_affordability_rank")["true_affordability_index"].is_monotonic_decreasing
    assert eligible.sort_values("rent_only_rank")["median_gross_rent_monthly"].is_monotonic_increasing
    assert eligible["rent_only_rank"].min() == eligible["true_affordability_rank"].min() == 1
    assert (eligible["rank_shift_vs_rent_only"] == eligible["rent_only_rank"] - eligible["true_affordability_rank"]).all()


def test_neighborhood_spot_checks(mart):
    rents = mart["median_gross_rent_monthly"]
    # Midtown–Times Square and SoHo–Little Italy–Hudson Square vs Mott Haven–Port Morris
    assert min(rents["MN0502"], rents["MN0201"]) > rents["BX0101"]
    borough = mart[mart["is_eligible"]].groupby("boroname")["pct_zero_vehicle_households"].median()
    assert borough["Staten Island"] < borough["Manhattan"]
    for nta in ["MN0702", "MN0701", "BK0602"]:  # Upper West Side, Lincoln Square, Park Slope
        assert mart.at[nta, "usable_park_acres_within_025mi"] > 0
