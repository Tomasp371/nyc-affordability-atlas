"""Verify delivery artifacts against the analytical data they describe."""

from html import unescape
from html.parser import HTMLParser
import json

import numpy as np
import pytest

from conftest import OUTPUT, ROOT


def test_audit_identifies_unmatched_tracts_and_top_tens(mart):
    report = unescape((ROOT / "reports" / "data_quality_audit.md").read_text(encoding="utf-8"))
    lower = report.casefold()
    for term in ["36047990100", "36081990100", "hidden gems", "cheap rent traps"]:
        assert term in lower
    eligible = mart[mart.is_eligible]
    for rank in ["true_affordability_rank", "rent_only_rank"]:
        for nta_code, row in eligible.nsmallest(10, rank).iterrows():
            assert nta_code in report or row.ntaname in report, (rank, row.ntaname)


class PageResources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.external = []
        self.payloads = {}
        self.script_id = None
        self.switches = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button" and "data-key" in attrs:
            self.switches[attrs["data-key"]] = attrs.get("aria-pressed")
        if tag == "script" and attrs.get("type") == "application/json":
            self.script_id = attrs["id"]
            self.payloads[self.script_id] = ""
        key = {"script": "src", "img": "src", "iframe": "src", "link": "href"}.get(tag)
        if tag == "link" and attrs.get("rel") not in {"stylesheet", "preload", "icon"}:
            return
        resource = attrs.get(key)
        if resource and not resource.startswith(("data:", "#")):
            self.external.append(resource)

    def handle_data(self, data):
        if self.script_id is not None:
            self.payloads[self.script_id] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.script_id = None


@pytest.fixture(scope="module")
def page_resources():
    page = (ROOT / "output" / "nyc_affordability_map.html").read_text(encoding="utf-8")
    parser = PageResources()
    parser.feed(page)
    parser.close()
    assert "<title" in page.lower() and "</html>" in page.lower()
    return parser


def test_standalone_html_has_no_external_page_resources(page_resources):
    assert not page_resources.external, page_resources.external


def test_map_embeds_export_and_layer_breaks(page_resources, mart):
    features = json.loads(page_resources.payloads["features"])
    export = json.loads(OUTPUT.with_suffix(".geojson").read_text(encoding="utf-8"))
    assert features == export
    layers = json.loads(page_resources.payloads["layer-data"])
    required = {"true_affordability_index", "pct_rent_burdened_30", "median_gross_rent_monthly",
                "est_monthly_transport_usd", "grocery_score", "leisure_score",
                "open_class_c_per_1k_renter_units"}
    assert required <= {layer["key"] for layer in layers} == set(page_resources.switches)
    assert {key for key, state in page_resources.switches.items() if state == "true"} == {"true_affordability_index"}
    eligible = mart[mart.is_eligible]
    for layer in layers:
        np.testing.assert_allclose(layer["cuts"], eligible[layer["key"]].quantile([.2, .4, .6, .8]))
