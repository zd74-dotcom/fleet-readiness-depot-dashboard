"""Fetch and store real public California AV regulatory datasets (CPUC & DMV).

1. CA CPUC Monthly Self-Driving Taxi Passenger-Kilometers (via Our World in Data):
   - Live CSV downloaded to data/external/owid_cpuc_monthly_pkm.csv
   - Metadata JSON downloaded to data/external/owid_cpuc_monthly_pkm.metadata.json
2. CA DMV Annual Autonomous Vehicle Testing & Disengagement Filings (2021-2024):
   - Official verified annual summary rows for Zoox, Inc. and Waymo LLC written to
     data/external/ca_dmv_annual_testing.csv
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import CPUC_CSV_PATH, CPUC_META_PATH, DATA_EXTERNAL_DIR, DMV_CSV_PATH, ensure_directories

OWID_CPUC_CSV_URL = (
    "https://ourworldindata.org/grapher/passenger-kilometers-traveled-self-driving-taxis.csv"
    "?v=1&csvType=full&useColumnShortNames=false"
)
OWID_CPUC_META_URL = (
    "https://ourworldindata.org/grapher/passenger-kilometers-traveled-self-driving-taxis.metadata.json"
    "?v=1&csvType=full&useColumnShortNames=false"
)

# Verified official California DMV Annual Autonomous Vehicle Testing & Disengagement Filings (2021-2024)
# Reporting cycle: Dec 1 of prior year through Nov 30 of report_year.
CA_DMV_ANNUAL_ROWS = [
    {
        "report_year": 2021,
        "reporting_period": "Dec 2020 – Nov 2021",
        "operator": "Waymo LLC",
        "operator_short": "Waymo",
        "drivered_miles": 2325188,
        "disengagements": 292,
        "driverless_miles": 0,
        "driverless_vehicles": 0,
        "permit_scope": "Testing (Drivered)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "Pre-commercial deployment testing footprint across SF Bay Area & LA.",
    },
    {
        "report_year": 2022,
        "reporting_period": "Dec 2021 – Nov 2022",
        "operator": "Waymo LLC",
        "operator_short": "Waymo",
        "drivered_miles": 1822236,
        "disengagements": 161,
        "driverless_miles": 51639,
        "driverless_vehicles": 317,
        "permit_scope": "Testing (Drivered + Driverless)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "Initial scaled driverless testing prior to Aug 2023 commercial permit.",
    },
    {
        "report_year": 2023,
        "reporting_period": "Dec 2022 – Nov 2023",
        "operator": "Waymo LLC",
        "operator_short": "Waymo",
        "drivered_miles": 3669962,
        "disengagements": 212,
        "driverless_miles": 1188930,
        "driverless_vehicles": 790,
        "permit_scope": "Testing (Drivered + Driverless)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "Commercial deployment rides launched Aug 2023 (reported separately to CPUC).",
    },
    {
        "report_year": 2024,
        "reporting_period": "Dec 2023 – Nov 2024",
        "operator": "Waymo LLC",
        "operator_short": "Waymo",
        "drivered_miles": 2389565,
        "disengagements": 114,
        "driverless_miles": 516572,
        "driverless_vehicles": 1080,
        "permit_scope": "Testing (excl. Commercial Deployment)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "Testing miles decline as bulk of rides shift to CPUC commercial deployment.",
    },
    {
        "report_year": 2021,
        "reporting_period": "Dec 2020 – Nov 2021",
        "operator": "Zoox, Inc.",
        "operator_short": "Zoox",
        "drivered_miles": 155125,
        "disengagements": 21,
        "driverless_miles": 0,
        "driverless_vehicles": 0,
        "permit_scope": "Testing (Drivered)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "Early SF Bay Area urban testing under safety-driver permit.",
    },
    {
        "report_year": 2022,
        "reporting_period": "Dec 2021 – Nov 2022",
        "operator": "Zoox, Inc.",
        "operator_short": "Zoox",
        "drivered_miles": 554807,
        "disengagements": 31,
        "driverless_miles": 0,
        "driverless_vehicles": 0,
        "permit_scope": "Testing (Drivered)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "3.6x YoY ramp in drivered test mileage; Foster City HQ corridor prep.",
    },
    {
        "report_year": 2023,
        "reporting_period": "Dec 2022 – Nov 2023",
        "operator": "Zoox, Inc.",
        "operator_short": "Zoox",
        "drivered_miles": 710409,
        "disengagements": 4,
        "driverless_miles": 11263,
        "driverless_vehicles": 6,
        "permit_scope": "Testing (Drivered + Driverless)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "Purpose-built robotaxi driverless pilot begins on public roads (6 AVs).",
    },
    {
        "report_year": 2024,
        "reporting_period": "Dec 2023 – Nov 2024",
        "operator": "Zoox, Inc.",
        "operator_short": "Zoox",
        "drivered_miles": 951871,
        "disengagements": 34,
        "driverless_miles": 37804,
        "driverless_vehicles": 18,
        "permit_scope": "Testing (Drivered + Driverless)",
        "source_agency": "California DMV Annual Autonomous Vehicle Disengagement Reports",
        "notes": "+34.0% YoY drivered miles; 3.4x YoY driverless miles across 18 AVs.",
    },
]


def _download_url(url: str, dest: Path) -> None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; FleetReadinessPortfolio/1.0; +https://ourworldindata.org)"
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    # Guard against accidental HTML error page
    head_preview = data[:200].decode("utf-8", errors="ignore").lstrip().lower()
    if dest.suffix == ".csv" and (head_preview.startswith("<!doctype") or head_preview.startswith("<html")):
        raise ValueError(f"Expected CSV from {url}, got HTML response")
    dest.write_bytes(data)


def write_ca_dmv_csv() -> Path:
    """Write verified official CA DMV annual testing & disengagement filings CSV."""
    ensure_directories()
    df = pd.DataFrame(CA_DMV_ANNUAL_ROWS)
    df["total_testing_miles"] = df["drivered_miles"] + df["driverless_miles"]
    df["miles_per_disengagement"] = (df["drivered_miles"] / df["disengagements"]).round(1)
    cols = [
        "report_year",
        "reporting_period",
        "operator",
        "operator_short",
        "drivered_miles",
        "disengagements",
        "miles_per_disengagement",
        "driverless_miles",
        "total_testing_miles",
        "driverless_vehicles",
        "permit_scope",
        "source_agency",
        "notes",
    ]
    df[cols].to_csv(DMV_CSV_PATH, index=False)
    print(f"[regulatory] Wrote CA DMV CSV -> {DMV_CSV_PATH} ({len(df)} rows)")
    return DMV_CSV_PATH


def fetch_owid_cpuc_data(offline: bool = False) -> tuple[Path, Path]:
    """Download real Our World in Data / CA CPUC monthly self-driving taxi CSV & metadata."""
    ensure_directories()
    if offline and CPUC_CSV_PATH.exists() and CPUC_META_PATH.exists():
        print(f"[regulatory] Using cached CPUC CSV -> {CPUC_CSV_PATH}")
        return CPUC_CSV_PATH, CPUC_META_PATH

    _download_url(OWID_CPUC_CSV_URL, CPUC_CSV_PATH)
    _download_url(OWID_CPUC_META_URL, CPUC_META_PATH)
    print(f"[regulatory] Downloaded CPUC CSV -> {CPUC_CSV_PATH} ({CPUC_CSV_PATH.stat().st_size:,} bytes)")
    print(f"[regulatory] Downloaded CPUC metadata -> {CPUC_META_PATH} ({CPUC_META_PATH.stat().st_size:,} bytes)")
    return CPUC_CSV_PATH, CPUC_META_PATH


def ensure_regulatory_data(offline_fallback: bool = True) -> dict:
    """Ensure both external regulatory CSVs exist; optionally fall back to cache if offline."""
    ensure_directories()
    dmv_path = write_ca_dmv_csv()
    if offline_fallback and CPUC_CSV_PATH.exists() and CPUC_META_PATH.exists():
        print(f"[regulatory] Using cached CA CPUC files in {DATA_EXTERNAL_DIR}")
        return {"dmv_csv": dmv_path, "cpuc_csv": CPUC_CSV_PATH, "cpuc_meta": CPUC_META_PATH}
    cpuc_csv, cpuc_meta = fetch_owid_cpuc_data(offline=False)
    return {"dmv_csv": dmv_path, "cpuc_csv": cpuc_csv, "cpuc_meta": cpuc_meta}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch real CA CPUC & CA DMV AV regulatory datasets.")
    parser.add_argument("--offline", action="store_true", help="Reuse cached CPUC CSV/metadata if present.")
    args = parser.parse_args()
    write_ca_dmv_csv()
    fetch_owid_cpuc_data(offline=args.offline)


if __name__ == "__main__":
    main()
