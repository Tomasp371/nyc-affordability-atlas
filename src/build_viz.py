"""Embed Folium's map, Leaflet and the neighborhood data in one offline document."""
import base64
from pathlib import Path
import re

import folium
from jinja2 import Environment

from .clean_transit import CAR_USD, TRANSIT_USD

HERE = Path(__file__).parent
LAYERS = [
    ("true_affordability_index", "Cost & livability", "Cost & livability index", "score",
     "Darkest blue marks the top fifth on the combined index. High local incomes and good transit can lift neighborhoods with expensive rents.", False),
    ("pct_rent_burdened_30", "Rent burden", "Rent-burdened households", "pct",
     "Share of renter households spending at least 30% of income on gross rent.", True),
    ("median_gross_rent_monthly", "Median rent paid", "Monthly gross rent paid", "usd",
     "Renter-weighted average of tract median gross rents, from the 2020–24 ACS.", True),
    ("est_monthly_transport_usd", "Transport cost", "Estimated monthly transport", "usd",
     f"Household scenario. \u0024{CAR_USD} × vehicle-owning share + \u0024{TRANSIT_USD} × transit commuter share.", True),
    ("grocery_score", "Grocery access", "Grocery access & price tier", "score",
     "Supermarket density, bodegas per supermarket and the share of value chains.", False),
    ("leisure_score", "Dining & parks", "Dining, nightlife & park access", "score",
     "Restaurant density, cuisines, social venues and park acres within a quarter mile.", False),
    ("open_class_c_per_1k_renter_units", "Housing quality", "Open Class C violations", "rate",
     "Immediately hazardous HPD violations per 1,000 renter homes, Jan 1–Dec 2, 2026.", True),
]


def build(geojson, data, output):
    vendor = HERE / "vendor" / "leaflet"
    css = (vendor / "leaflet.css").read_text(encoding="utf-8")

    def embed_image(match):
        encoded = base64.b64encode((vendor / match[1]).read_bytes()).decode("ascii")
        return f"url(data:image/png;base64,{encoded})"

    css = re.sub(r"url\((images/[\w.-]+)\)", embed_image, css)
    library = (vendor / "leaflet.js").read_text(encoding="utf-8").split("//# sourceMappingURL=")[0]
    map_obj = folium.Map(location=[40.71, -73.98], tiles=None, zoom_start=10, min_zoom=9,
                         max_zoom=16, zoom_snap=.25, zoom_control=False, attribution_control=False)
    map_obj._id = "nyc"  # Stable map target across rebuilds.
    peer = data[data.is_eligible]
    layers = [dict(key=key, label=label, title=title, unit=unit, note=note, adverse=adverse,
                   cuts=peer[key].quantile([.2, .4, .6, .8]).tolist())
              for key, label, title, unit, note, adverse in LAYERS]
    template = Environment(autoescape=True).from_string((HERE / "atlas.html").read_text(encoding="utf-8"))
    document = template.render(
        title="NYC affordability atlas", count=len(peer), layers=layers,
        map_id=map_obj.get_name(), init=map_obj._template.module.script(map_obj, {}),
        tracts=geojson.with_name("nyc_tract_affordability.geojson").read_text(encoding="utf-8").replace("<", r"\u003c"),
        tract_js=(HERE / "tract_explorer.js").read_text(encoding="utf-8"),
        license=(vendor / "LICENSE").read_text(encoding="utf-8"), leaflet=library, leaflet_css=css,
        css=(HERE / "atlas.css").read_text(encoding="utf-8"), js=(HERE / "atlas.js").read_text(encoding="utf-8"),
        features=geojson.read_text(encoding="utf-8").replace("<", r"\u003c"),
        car=CAR_USD, transit=TRANSIT_USD,
    )
    output.write_text(document, encoding="utf-8")
