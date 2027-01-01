"""Single CLI entrypoint for the Fleet Readiness & Depot Performance Dashboard pipeline."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

# Ensure project root is importable regardless of cwd
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

from src.analytics import run_analytics_and_export
from src.charts import generate_all_charts
from src.build_excel_scorecard import build_workbook
from src.config import DASHBOARD_VENDOR_DIR, ensure_directories
from src.database import build_sqlite_database
from src.fetch_regulatory_data import ensure_regulatory_data
from src.report_generator import generate_executive_report
from src.simulate_fleet_data import generate_all_simulated_data


def _bundle_local_plotly_js() -> Path:
    """Copy Python's local plotly.min.js into dashboard/vendor/ for offline zero-CDN execution."""
    import plotly

    src_js = Path(plotly.__file__).resolve().parent / "package_data" / "plotly.min.js"
    if not src_js.exists():
        raise FileNotFoundError(f"Could not locate bundled plotly.min.js at {src_js}")
    ensure_directories()
    dst_js = DASHBOARD_VENDOR_DIR / "plotly.min.js"
    shutil.copy2(src_js, dst_js)
    print(f"[vendor] Copied offline plotly.min.js -> {dst_js} ({dst_js.stat().st_size / 1e6:.2f} MB)")
    return dst_js


def print_summary(payload: dict) -> None:
    net = payload["windows"]["full_180d"]["network"]["kpis"]
    depots = payload["windows"]["full_180d"]["depot_scorecard"]
    sim_b = payload["simulator"]["scenarios_network"]["base"]

    print("\n" + "=" * 72)
    print("  FLEET READINESS & DEPOT PERFORMANCE — PIPELINE SUMMARY (180 DAYS)")
    print("=" * 72)
    print(f"  1. Vehicle Readiness Rate : {net['readiness_rate_pct']:.2f}%  (Pre-shift: {net['pre_shift_ready_pct']:.2f}%)")
    print(f"  2. Corrective MTTR        : {net['corrective_mttr_hrs']:.2f} h (Median: {net['corrective_mttr_p50_hrs']:.2f}h | P90: {net['corrective_mttr_p90_hrs']:.2f}h)")
    print(f"  3. Fleet Utilization      : {net['fleet_utilization_pct']:.2f}%  (Ready-fleet: {net['ready_fleet_utilization_pct']:.2f}%)")
    print(f"  4. Maintenance TAT (All)  : {net['maint_tat_hrs']:.2f} h (PCE: {net['pce_pct']:.1f}% | NVA Wait: {net['nva_pct']:.1f}%)")
    print(f"  5. Total Vehicle Downtime : {net['total_downtime_hrs']:,.1f} h ({net['downtime_pct']:.2f}% | {net['downtime_hrs_per_vehicle_month']:.1f}h/AV/mo)")
    print(f"  6. On-Time Dispatch Rate  : {net['ontime_dispatch_pct']:.2f}%  (Late: {net['late_dispatch_pct']:.2f}% | Missed: {net['missed_dispatch_pct']:.2f}%)")
    print(f"  7. Depot Readiness Spread : {net['depot_readiness_spread_pp']:.2f} pp ({depots[0]['depot_id']} {depots[0]['readiness_rate_pct']:.2f}% vs {depots[-1]['depot_id']} {depots[-1]['readiness_rate_pct']:.2f}%)")
    print("-" * 72)
    print(f"  Base Optimization (All 6) : Readiness {sim_b['readiness_base_pct']:.2f}% -> {sim_b['readiness_new_pct']:.2f}% (+{sim_b['readiness_delta_pp']:.2f} pp)")
    print(f"                              MTTR {sim_b['mttr_base_hrs']:.2f}h -> {sim_b['mttr_new_hrs']:.2f}h (-{sim_b['mttr_reduction_pct']:.1f}%)")
    print(f"                              On-Time {sim_b['ontime_base_pct']:.2f}% -> {sim_b['ontime_new_pct']:.2f}% (+{sim_b['ontime_delta_pp']:.2f} pp)")
    print(f"                              Annualized Hrs Unlocked: {sim_b['annualized_hrs_unlocked']:,.0f} h (+{sim_b['equiv_ready_vehicles']:.1f} AVs)")
    print("=" * 72 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Fleet Readiness & Depot Performance pipeline.")
    parser.add_argument("--skip-simulate", action="store_true", help="Reuse existing CSVs under data/raw/.")
    parser.add_argument("--fetch-regulatory", action="store_true", help="Re-download live CA CPUC data from Our World in Data.")
    args = parser.parse_args()

    ensure_directories()
    if not args.skip_simulate:
        generate_all_simulated_data()
    ensure_regulatory_data(offline_fallback=not args.fetch_regulatory)
    build_sqlite_database()
    payload = run_analytics_and_export()
    generate_all_charts(payload)
    generate_executive_report(payload)
    build_workbook()
    _bundle_local_plotly_js()
    print_summary(payload)


if __name__ == "__main__":
    main()
