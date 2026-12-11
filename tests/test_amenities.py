"""Store, license, and park access checks against their original records."""

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from conftest import INTERIM, RAW


COUNTIES = {"BRONX", "KINGS", "NEW YORK", "QUEENS", "RICHMOND"}


def check_rate(actual, counts, denominator, scale):
    n = counts.reindex(actual.index, fill_value=0)
    expected = scale * n / denominator.replace(0, np.nan)
    np.testing.assert_allclose(actual.to_numpy(dtype=float, na_value=np.nan),
                               expected.to_numpy(dtype=float, na_value=np.nan),
                               atol=1e-6, rtol=1e-6, equal_nan=True)


def test_store_cleaning_and_chain_tiers(mart):
    raw = pd.read_csv(RAW / "nys_retail_food_stores.csv", dtype=str)
    raw = raw[raw.County.isin(COUNTIES)].set_index("License Number")
    stores = pd.read_parquet(INTERIM / "food_stores.parquet")
    stores["license_number"] = stores["license_number"].astype(str)
    stores = stores.set_index("license_number")
    assert raw.index.is_unique and stores.index.is_unique
    assert set(raw.index) == set(stores.index)
    known = pd.to_numeric(raw["Square Footage"], errors="coerce").gt(0)
    assert (~known).sum() == 2710
    assert stores.sqft_known.eq(known.reindex(stores.index)).all()
    assert not (stores.is_bodega & stores.is_supermarket).any()
    assert not stores.loc[~stores.sqft_known, "is_bodega"].all()
    for aliases in [("C TOWN", "C TOWN SUPERMARKET"), ("FINE FARE", "FINE FARE SUPERMARKET")]:
        identified = stores.loc[raw[raw["DBA Name"].isin(aliases)].index]
        assert len(identified) > 1 and identified.chain.notna().all()
        assert identified.chain.nunique() == 1 and identified.is_supermarket.all()
    for branch, tier in [("WESTERN BEEF 10", "budget"), ("SHOPRITE OF AMBOY ROAD", "budget"),
                         ("GRISTEDES 34", "premium")]:
        classified = stores.loc[raw[raw["DBA Name"] == branch].index]
        assert len(classified) and classified.tier.str.lower().eq(tier).all(), branch
    full = stores[stores.is_supermarket]
    all_full = full.groupby("nta2020").size()
    check_rate(mart.full_supermarkets_per_10k, all_full, mart.population, 10000)
    check_rate(mart.bodega_to_supermarket_ratio, stores[stores.is_bodega].groupby("nta2020").size(),
               all_full.reindex(mart.index, fill_value=0), 1)
    for sample_name, field in [("KEY FOOD", "pct_budget_grocery_share"),
                               ("WHOLE FOODS MARKET", "pct_premium_grocery_share")]:
        sample = stores.loc[raw[raw["DBA Name"] == sample_name].index]
        assert sample.is_supermarket.all() and sample.tier.notna().all()
        assert sample.tier.nunique() == 1
        label = sample.tier.iloc[0]
        assert field.split("_")[1] in label.lower()
        count = full[full.tier == label].groupby("nta2020").size()
        check_rate(mart[field], count, all_full.reindex(mart.index, fill_value=0), 100)


def test_nyc_primary_on_premises_licenses(mart):
    raw = pd.read_csv(RAW / "nys_liquor_active_licenses.csv", dtype=str)
    city = raw[raw["Premises County"].str.upper().isin(COUNTIES)]
    venues = pd.read_parquet(INTERIM / "liquor_venues.parquet")
    assert venues.license_permit_id.is_unique
    assert venues.license_permit_id.isin(city["License Permit ID"]).all()
    class_pairs = city.set_index("License Permit ID")["Description"].to_dict()
    desc = venues.license_permit_id.map(class_pairs).str.lower()
    assert desc.notna().all()
    assert desc.isin(["restaurant", "club", "catering establishment"]).any()
    assert not desc.str.contains("grocery|liquor store|wine store|wholesal|drug store|off premises|additional bar").any()
    check_rate(mart.on_premises_bars_per_1k_pop, venues.groupby("nta2020").size(), mart.population, 1000)


@pytest.mark.parametrize("nta_code,park_code", [("MN0702", "M010"), ("BK0602", "B073")])
def test_adjacent_park_acreage(mart, nta_code, park_code):
    # Each park occupies its own NTA. A neighboring NTA must receive at least
    # the accessible part of this particular park under the 1,320-foot model.
    ntas = gpd.read_file(RAW / "nyc_2020_ntas.geojson").set_index("nta2020").to_crs(2263)
    parks = gpd.read_file(RAW / "nyc_parks_properties.geojson").set_index("gispropnum").to_crs(2263)
    boundary = ntas.at[nta_code, "geometry"]
    park = parks.at[park_code, "geometry"]
    from_neighbor = boundary.buffer(1320).intersection(park).area / 43560
    assert from_neighbor > 20
    assert mart.at[nta_code, "usable_park_acres_within_025mi"] >= from_neighbor - 1
    check_rate(mart.park_acres_per_1k_pop, mart.usable_park_acres_within_025mi, mart.population, 1000)
