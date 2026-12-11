"""Assemble the canonical NTA mart and score residential peers."""
import numpy as np
import pandas as pd
import shapely

from .geo_utils import WEB, polygonal

# A positive sign means higher values receive a better score.
COMPONENTS = {
    "housing_score": {"median_gross_rent_monthly": -1, "rent_to_income_pct": -1, "pct_rent_burdened_30": -1},
    "transport_score": {"est_monthly_transport_usd": -1, "subway_complexes_within_05mi": 1,
                        "est_mean_commute_minutes": -1},
    "grocery_score": {"full_supermarkets_per_10k": 1, "bodega_to_supermarket_ratio": -1,
                      "pct_budget_grocery_share": 1},
    "leisure_score": {"restaurants_per_1k_pop": 1, "cuisine_diversity_shannon": 1,
                      "on_premises_bars_per_1k_pop": 1, "park_acres_per_1k_pop": 1},
    "housing_quality_score": {"open_class_c_per_1k_renter_units": -1, "rent_impairing_open_per_1k_renter_units": -1},
}
WEIGHTS = {"housing_score": .40, "transport_score": .20, "grocery_score": .15,
           "leisure_score": .10, "housing_quality_score": .15}


def assemble(spine, tables):
    data = spine.copy()
    for table in tables:
        if set(table.index) != set(spine.index):
            raise ValueError("A pillar does not cover the full NTA spine")
        data = data.join(table, validate="one_to_one")
    data["is_eligible"] = (data.is_residential & data.population.ge(1000)
                           & data.median_gross_rent_monthly.gt(0) & data.median_household_income.gt(0))
    peer = data.loc[data.is_eligible].copy()
    for score, directions in COMPONENTS.items():
        parts = {}
        for col, sign in directions.items():
            observed = peer[col]
            # No supermarket gives the least favorable access value for these two inputs.
            # Keep the published raw ratios null because they have no denominator.
            if col == "bodega_to_supermarket_ratio":
                observed = observed.mask(peer.full_supermarkets.eq(0), np.inf)
            if col == "pct_budget_grocery_share":
                observed = observed.mask(peer.full_supermarkets.eq(0), 0)
            rank = observed.rank(ascending=(sign > 0), method="average")
            parts[col] = (rank - 1) * 100 / (rank.count() - 1) if rank.count() > 1 else rank * 0 + 50
        data[score] = pd.DataFrame(parts).mean(axis=1, skipna=False)
    data["true_affordability_index"] = sum(data[name] * weight for name, weight in WEIGHTS.items())
    if data.loc[data.is_eligible, "true_affordability_index"].isna().any():
        raise ValueError("An eligible neighborhood lacks a component. Review source coverage.")
    for name, field, ascending in [("rent_only_rank", "median_gross_rent_monthly", True),
                                   ("true_affordability_rank", "true_affordability_index", False)]:
        data[name] = data.loc[data.is_eligible, field].rank(ascending=ascending, method="min").astype("Int64")
    data["rank_shift_vs_rent_only"] = data.rent_only_rank - data.true_affordability_rank
    return data


def export(data, folder):
    tabular = pd.DataFrame(data.drop(columns="geometry")).reset_index()
    stem = "nyc_nta_affordability"
    tabular.to_csv(folder / (stem + ".csv"), index=False)
    tabular.to_parquet(folder / (stem + ".parquet"), index=False)
    # Simplify the polygon coverage together where GEOS supports it, retaining shared edges.
    web = data.copy()
    geoms = web.geometry.array
    if hasattr(shapely, "coverage_simplify") and shapely.coverage_is_valid(geoms):
        web.geometry = shapely.coverage_simplify(geoms, tolerance=25)
    else:
        web.geometry = web.geometry.simplify(12, preserve_topology=True)
    web = web.to_crs(WEB)
    web.geometry = web.geometry.make_valid().map(polygonal)
    payload = web.reset_index().to_json(drop_id=True, na="null", separators=(",", ":"))
    (folder / (stem + ".geojson")).write_text(payload, encoding="utf-8")
