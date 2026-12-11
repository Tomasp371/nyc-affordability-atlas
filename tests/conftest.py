"""Shared fixtures for acceptance tests against a completed local run."""

from pathlib import Path

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUTPUT = ROOT / "data" / "processed" / "nyc_nta_affordability"


@pytest.fixture(scope="session")
def mart():
    return pd.read_parquet(OUTPUT.with_suffix(".parquet")).set_index("nta2020").sort_index()
