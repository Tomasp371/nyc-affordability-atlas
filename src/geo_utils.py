"""Read-only inputs, canonical NTA geometries and shared spatial operations."""
from pathlib import Path
import re

import geopandas as gpd
import pandas as pd
import shapely

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
FEET = 2263
WEB = 4326
SQFT_PER_ACRE = 43560
COUNTIES = {"BRONX": "Bronx", "KINGS": "Brooklyn", "NEW YORK": "Manhattan",
            "QUEENS": "Queens", "RICHMOND": "Staten Island"}


def read_spine():
    g = gpd.read_file(RAW / "nyc_2020_ntas.geojson").to_crs(FEET)
    g = g[["nta2020", "ntaname", "boroname", "ntatype", "geometry"]].copy()
    g["ntatype"] = g.ntatype.astype(str)
    g["is_residential"] = g.ntatype.eq("0")
    g.geometry = g.geometry.make_valid()
    if g.nta2020.hasnans or not g.nta2020.is_unique:
        raise ValueError("Missing or duplicate NTA key")
    return g.set_index("nta2020").sort_index()


def ratio(numerator, denominator, scale=1):
    return numerator.div(denominator.where(denominator.gt(0))).mul(scale)


def read_counties(filename, county_col):
    rows = pd.read_csv(RAW / filename, dtype=str)
    borough = rows[county_col].str.strip().str.upper().map(COUNTIES)
    return rows.loc[borough.notna()].assign(borough=borough), len(rows)


def parse_wkt(frame):
    number = r"([-+]?(?:\d+\.?\d*|\.\d+))"
    pattern = rf"^\s*POINT\s*\(\s*{number}\s+{number}\s*\)\s*$"
    xy = frame["Georeference"].str.extract(pattern, flags=re.I).astype(float)
    return frame.assign(longitude=xy[0], latitude=xy[1])


def valid_coords(frame):
    # Broad city envelope. The actual land polygon determines membership.
    return frame.longitude.between(-74.26, -73.69) & frame.latitude.between(40.49, 40.93)


def project_points(frame):
    return gpd.GeoSeries(gpd.points_from_xy(frame.longitude, frame.latitude),
                         index=frame.index, crs=WEB).to_crs(FEET)


def locate(frame, spine):
    """Assign distinct valid coordinates once; preserve every input row and its index."""
    coords = frame.loc[valid_coords(frame), ["longitude", "latitude"]].drop_duplicates()
    points = gpd.GeoDataFrame(coords, geometry=project_points(coords))
    hits = gpd.sjoin(points, spine[["geometry"]], how="inner", predicate="within")
    # In a microscopic shared-boundary overlap choose the lexical NTA key deterministically.
    key = ["longitude", "latitude"]
    area_key = spine.index.name
    lookup = hits.sort_values(area_key).drop_duplicates(key).set_index(key)[area_key]
    return pd.Series(lookup.reindex(pd.MultiIndex.from_frame(frame[key])).array, index=frame.index,
                     name=area_key, dtype="string")


def geo_counts(frame):
    return {"invalid_coords": int((~valid_coords(frame)).sum()), "matched": int(frame.nta2020.notna().sum())}


def counts(frame, spine, **columns):
    """Count observed flags (or sum counts), adding true zeros for unmatched NTAs."""
    return (frame.groupby("nta2020").agg(**columns).reindex(spine.index, fill_value=0).astype(int))


def polygonal(geometry):
    """Retain areal pieces if a validity repair also produced linework."""
    if geometry.geom_type in {"Polygon", "MultiPolygon"}:
        return geometry
    parts = [polygonal(part) for part in shapely.get_parts(geometry)
             if part.geom_type in {"Polygon", "MultiPolygon", "GeometryCollection"}]
    return shapely.union_all(parts) if parts else shapely.Polygon()
