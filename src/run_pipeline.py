"""Build phases 2–4 with local immutable inputs. Run: python src/run_pipeline.py."""
import hashlib
import json
import logging
from pathlib import Path
import sys
import tempfile

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import build_audit, build_mart, build_tracts, build_viz, clean_census, clean_food, clean_hpd, clean_leisure, clean_transit
from src.geo_utils import RAW, ROOT, read_spine


def verify_manifest():
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    entries = manifest["datasets"]
    if len({entry["relative_path"] for entry in entries}) != 18:
        raise ValueError("Expected the 18 distinct inputs in the frozen manifest")
    for entry in entries:
        path = ROOT / entry["relative_path"]
        with path.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if actual != entry["sha256"]:
            raise ValueError(f"Input digest differs from manifest for {path.name}")


def publish(stage):
    """Install complete generated files by atomic rename. Roll back on a locked destination."""
    files = sorted(path for path in stage.rglob("*") if path.is_file())
    previous = stage / "previous"
    installed = []
    saved = []
    try:
        for source in files:
            relative = source.relative_to(stage)
            dest = ROOT / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                backup = previous / relative
                backup.parent.mkdir(parents=True, exist_ok=True)
                dest.replace(backup)
                saved.append((backup, dest))
            source.replace(dest)
            installed.append(dest)
    except OSError:
        for dest in reversed(installed):
            dest.unlink()
        for backup, dest in reversed(saved):
            backup.replace(dest)
        raise


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    verify_manifest()
    spine = read_spine()
    logging.info("Verified all 18 SHA-256 digests. Loaded %d NTAs.", len(spine))
    with tempfile.TemporaryDirectory(prefix=".nta-build-", dir=ROOT) as work:
        stage = Path(work)
        interim = stage / "data" / "interim"
        processed = stage / "data" / "processed"
        for path in [interim, processed, stage / "reports", stage / "output"]:
            path.mkdir(parents=True)
        census, cstats = clean_census.clean(spine, interim)
        stats = {"census": cstats}
        tables = [census]
        for name, transform in [("transit", clean_transit.clean), ("food", clean_food.clean),
                                ("restaurants", clean_leisure.restaurants), ("liquor", clean_leisure.liquor),
                                ("parks", clean_leisure.parks), ("hpd", clean_hpd.clean)]:
            table, stats[name] = transform(spine, census, interim)
            tables.append(table)
            logging.info("Completed %s for %d NTAs", name, len(table))
        mart = build_mart.assemble(spine, tables)
        build_mart.export(mart, processed)
        build_audit.write(mart, stats, stage / "reports" / "data_quality_audit.md")
        count = build_tracts.build(interim, processed, stage / "reports" / "tract_data_audit.md")
        logging.info("Built %d census tracts, including source margins and bounds", count)
        build_viz.build(processed / "nyc_nta_affordability.geojson", mart, stage / "output" / "nyc_affordability_map.html")
        publish(stage)
    logging.info("Published %d NTA rows, %d ranked neighborhoods, the audit and the offline atlas.",
                 len(mart), mart.is_eligible.sum())


if __name__ == "__main__":
    main()
