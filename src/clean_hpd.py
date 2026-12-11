"""Spatial reassignment of HPD events, preserving distinct building denominators."""
import pandas as pd

from .geo_utils import RAW, counts, geo_counts, locate, ratio


def clean(spine, census, interim):
    columns = ["violationid", "buildingid", "class", "violationstatus", "rentimpairing",
               "latitude", "longitude", "inspectiondate"]
    df = pd.read_csv(RAW / "nyc_hpd_violations_2026_ytd.csv", usecols=columns,
                     dtype={"violationid": str, "buildingid": str})
    if df.violationid.isna().any() or df.violationid.duplicated().any():
        raise ValueError("HPD violation IDs must be unique")
    df["nta2020"] = locate(df, spine)
    df["open"] = df.violationstatus.eq("Open")
    df["open_c"] = df.open & df["class"].eq("C")
    df["open_b"] = df.open & df["class"].eq("B")
    df["open_rent"] = df.open & df.rentimpairing.eq("Y")
    nta = counts(df, spine, hpd_total_violations_2026=("violationid", "size"),
                 hpd_open_violations_2026=("open", "sum"), hpd_open_class_c_2026=("open_c", "sum"),
                 hpd_open_class_b_2026=("open_b", "sum"), hpd_rent_impairing_open_2026=("open_rent", "sum"))
    buildings = df.loc[df.open_c].groupby("nta2020").buildingid.nunique()
    nta["hpd_distinct_buildings_with_open_c"] = buildings.reindex(nta.index, fill_value=0)
    nta["open_class_c_per_1k_renter_units"] = ratio(nta.hpd_open_class_c_2026, census.renter_occupied_units, 1000)
    nta["rent_impairing_open_per_1k_renter_units"] = ratio(nta.hpd_rent_impairing_open_2026, census.renter_occupied_units, 1000)
    nta.to_parquet(interim / "hpd.parquet")
    return nta, {"rows": len(df), "open": int(df.open.sum()), "open_c": int(df.open_c.sum()),
                 "start": str(df.inspectiondate.min())[:10], "end": str(df.inspectiondate.max())[:10],
                 **geo_counts(df)}
