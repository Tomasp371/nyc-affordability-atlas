"""Consolidate station complexes and measure cross-boundary transit access."""
import numpy as np
import pandas as pd
import shapely

from .geo_utils import RAW, counts, geo_counts, locate, project_points

TRANSIT_USD = 132
CAR_USD = 700


def transport_cost(vehicle_share, transit_share):
    """Monthly scenario for a representative household, with shares expressed as fractions."""
    return CAR_USD * vehicle_share + TRANSIT_USD * transit_share


def clean(spine, census, interim):
    raw = pd.read_csv(RAW / "mta_subway_stations.csv", dtype={"Complex ID": str})
    raw["borough"] = raw.Borough.map({"Bk": "Brooklyn", "M": "Manhattan", "Q": "Queens",
                                      "Bx": "Bronx", "SI": "Staten Island"})
    raw["ada_full"] = raw.ADA.eq(1)
    raw["ada_partial"] = raw.ADA.eq(2)
    # Median coordinate is robust to repeated route rows within a single complex.
    grouped = raw.groupby("Complex ID", sort=True).agg(
        latitude=("GTFS Latitude", "median"), longitude=("GTFS Longitude", "median"),
        daytime_routes=("Daytime Routes", lambda s: " ".join(sorted(set(" ".join(s.dropna()).split())))),
        ada_full=("ada_full", "any"), ada_partial=("ada_partial", "any"), borough=("borough", "first")
    ).rename_axis("complex_id").reset_index()
    grouped["nta2020"] = locate(grouped, spine)
    grouped.to_parquet(interim / "subway_complexes.parquet", index=False)
    nta = counts(grouped, spine, subway_complexes=("complex_id", "size"),
                 ada_full_complexes=("ada_full", "sum"))
    stations = project_points(grouped).array
    tree = shapely.STRtree(stations)
    pairs = tree.query(spine.geometry.array, predicate="dwithin", distance=2640)
    nta["subway_complexes_within_05mi"] = np.bincount(pairs[0], minlength=len(nta))
    _, feet = tree.query_nearest(spine.geometry.array, return_distance=True, all_matches=False)
    nta["nearest_complex_miles"] = feet / 5280
    nta["est_monthly_transport_usd"] = transport_cost(1 - census.pct_zero_vehicle_households / 100,
                                                   census.pct_transit_commuters / 100)
    return nta, {"rows": len(raw), "complexes": len(grouped), **geo_counts(grouped)}
