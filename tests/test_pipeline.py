"""Automated verification suite for Fleet Readiness & Depot Performance Dashboard."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import (
    CPUC_CSV_PATH,
    DASHBOARD_DIR,
    DASHBOARD_JS_PATH,
    DASHBOARD_JSON_PATH,
    DASHBOARD_VENDOR_DIR,
    DATA_RAW_DIR,
    DMV_CSV_PATH,
    FIGURES_DIR,
    LAGGING_DEPOT_IDS,
    REPORT_MD_PATH,
    SQLITE_DB_PATH,
)
from src.simulator_model import evaluate_counterfactual_from_params


@pytest.mark.skipif(
    not (DATA_RAW_DIR / "vehicle_daily_status.csv").exists(),
    reason="Raw simulated CSVs not generated locally (run src/run_pipeline.py)",
)
def test_raw_csvs_exist_and_counts():
    depots = pd.read_csv(DATA_RAW_DIR / "depots.csv")
    vehicles = pd.read_csv(DATA_RAW_DIR / "vehicles.csv")
    wo = pd.read_csv(DATA_RAW_DIR / "maintenance_work_orders.csv")
    daily = pd.read_csv(DATA_RAW_DIR / "vehicle_daily_status.csv")
    dsp = pd.read_csv(DATA_RAW_DIR / "dispatch_logs.csv")

    assert len(depots) == 6
    assert len(vehicles) == 200
    assert len(daily) == 36000
    assert len(wo) > 5000
    assert len(dsp) > 40000
    assert vehicles["vehicle_id"].nunique() == 200
    assert set(depots["depot_id"]) == set(daily["depot_id"])


@pytest.mark.skipif(
    not (DATA_RAW_DIR / "vehicle_daily_status.csv").exists(),
    reason="Raw simulated CSVs not generated locally (run src/run_pipeline.py)",
)
def test_exact_24h_daily_conservation():
    daily = pd.read_csv(DATA_RAW_DIR / "vehicle_daily_status.csv")
    cols = [
        "active_service_hrs",
        "idle_ready_hrs",
        "charging_turnaround_hrs",
        "scheduled_pm_hrs",
        "unscheduled_downtime_hrs",
    ]
    for c in cols:
        assert (daily[c] >= 0.0).all(), f"Negative hours found in {c}"
    total = daily[cols].sum(axis=1)
    max_err = (total - 24.0).abs().max()
    assert max_err < 1e-5, f"24h conservation error too large: {max_err}"


@pytest.mark.skipif(
    not (DATA_RAW_DIR / "maintenance_work_orders.csv").exists(),
    reason="Raw simulated CSVs not generated locally (run src/run_pipeline.py)",
)
def test_exact_work_order_tat_conservation():
    wo = pd.read_csv(DATA_RAW_DIR / "maintenance_work_orders.csv")
    stages = [
        "intake_queue_hrs",
        "diagnostics_hrs",
        "parts_wait_hrs",
        "active_repair_hrs",
        "calibration_qa_hrs",
    ]
    for s in stages:
        assert (wo[s] >= 0.0).all(), f"Negative hours in {s}"
    stage_sum = wo[stages].sum(axis=1)
    max_err = (stage_sum - wo["total_tat_hrs"]).abs().max()
    assert max_err < 1e-5, f"TAT conservation error too large: {max_err}"

    active_err = (
        wo["diagnostics_hrs"] + wo["active_repair_hrs"] + wo["calibration_qa_hrs"] - wo["active_mttr_hrs"]
    ).abs().max()
    assert active_err < 1e-5


@pytest.mark.skipif(
    not (DATA_RAW_DIR / "vehicle_daily_status.csv").exists(),
    reason="Raw simulated CSVs not generated locally (run src/run_pipeline.py)",
)
def test_cross_table_downtime_reconciliation():
    wo = pd.read_csv(DATA_RAW_DIR / "maintenance_work_orders.csv")
    daily = pd.read_csv(DATA_RAW_DIR / "vehicle_daily_status.csv")

    wo_tot = wo["total_tat_hrs"].sum()
    daily_tot = (daily["unscheduled_downtime_hrs"] + daily["scheduled_pm_hrs"]).sum()
    # Daily merged intervals should closely match summed work-order durations (rare overlap <= 1.5%)
    rel_diff = abs(wo_tot - daily_tot) / wo_tot
    assert rel_diff < 0.015, f"WO total ({wo_tot:.1f}) vs daily ({daily_tot:.1f}) diff {rel_diff:.4f}"


@pytest.mark.skipif(
    not SQLITE_DB_PATH.exists(),
    reason="SQLite DB not built locally (run src/run_pipeline.py)",
)
def test_sqlite_views_match_analytics_json():
    assert SQLITE_DB_PATH.exists()
    conn = sqlite3.connect(str(SQLITE_DB_PATH))
    try:
        sql_df = pd.read_sql_query("SELECT * FROM v_depot_scorecard", conn).set_index("depot_id")
    finally:
        conn.close()

    payload = json.loads(DASHBOARD_JSON_PATH.read_text(encoding="utf-8"))
    py_rows = {r["depot_id"]: r for r in payload["windows"]["full_180d"]["depot_scorecard"]}

    for did, row in py_rows.items():
        s = sql_df.loc[did]
        assert abs(s["readiness_rate_pct"] - row["readiness_rate_pct"]) < 0.05
        assert abs(s["fleet_utilization_pct"] - row["fleet_utilization_pct"]) < 0.05
        assert abs(s["corrective_mttr_hrs"] - row["corrective_mttr_hrs"]) < 0.05
        assert abs(s["maint_tat_hrs"] - row["maint_tat_hrs"]) < 0.05
        assert abs(s["downtime_pct"] - row["downtime_pct"]) < 0.05
        assert abs(s["ontime_dispatch_pct"] - row["ontime_dispatch_pct"]) < 0.05


def test_realistic_kpi_ranges():
    payload = json.loads(DASHBOARD_JSON_PATH.read_text(encoding="utf-8"))
    net = payload["windows"]["full_180d"]["network"]["kpis"]
    assert 72.0 <= net["readiness_rate_pct"] <= 95.0
    assert 2.0 <= net["corrective_mttr_hrs"] <= 10.0
    assert 50.0 <= net["fleet_utilization_pct"] <= 85.0
    assert 80.0 <= net["ontime_dispatch_pct"] <= 99.0
    assert net["depot_readiness_spread_pp"] >= 2.0


def test_simulator_monotonicity_and_parity():
    payload = json.loads(DASHBOARD_JSON_PATH.read_text(encoding="utf-8"))
    sim = payload["simulator"]
    dp = sim["depot_params"]

    base_zero = evaluate_counterfactual_from_params(dp, 0.0, 0.0, 0.0, 0.0)
    assert abs(base_zero["downtime_hrs_recovered"]) < 1e-6
    assert abs(base_zero["readiness_delta_pp"]) < 1e-6

    con = evaluate_counterfactual_from_params(dp, 0.20, 0.15, 0.08, 0.20)
    rec = evaluate_counterfactual_from_params(dp, 0.40, 0.30, 0.15, 0.38)
    amb = evaluate_counterfactual_from_params(dp, 0.55, 0.45, 0.25, 0.55)

    assert con["readiness_new_pct"] < rec["readiness_new_pct"] < amb["readiness_new_pct"]
    assert con["mttr_new_hrs"] > rec["mttr_new_hrs"] > amb["mttr_new_hrs"]
    assert con["ontime_new_pct"] < rec["ontime_new_pct"] < amb["ontime_new_pct"]

    # Check stored scenario parity
    stored_base = sim["scenarios_network"]["base"]
    assert abs(stored_base["readiness_new_pct"] - rec["readiness_new_pct"]) < 1e-6
    assert abs(stored_base["mttr_new_hrs"] - rec["mttr_new_hrs"]) < 1e-6

    # Check lagging cohort targeting
    lag = evaluate_counterfactual_from_params(dp, 0.40, 0.30, 0.15, 0.38, target_depot_ids=LAGGING_DEPOT_IDS)
    for row in lag["per_depot"]:
        if row["depot_id"] not in LAGGING_DEPOT_IDS:
            assert abs(row["downtime_hrs_recovered"]) < 1e-6
        else:
            assert row["downtime_hrs_recovered"] > 0


def test_artifacts_exist_and_nonempty():
    expected_pngs = [
        "01_fleet_readiness_utilization_trends.png",
        "02_depot_performance_scorecard.png",
        "03_mttr_tat_stage_decomposition.png",
        "04_downtime_pareto_subsystems.png",
        "05_ontime_dispatch_root_causes.png",
        "06_optimization_scenarios_impact.png",
        "07_ca_regulatory_benchmark_zoox_waymo.png",
    ]
    for name in expected_pngs:
        p = FIGURES_DIR / name
        assert p.exists() and p.stat().st_size > 20000, f"Missing or tiny PNG: {p}"

    assert REPORT_MD_PATH.exists() and REPORT_MD_PATH.stat().st_size > 2000
    assert (DASHBOARD_DIR / "index.html").exists()
    assert (DASHBOARD_DIR / "styles.css").exists()
    assert (DASHBOARD_DIR / "app.js").exists()
    assert DASHBOARD_JS_PATH.exists() and DASHBOARD_JS_PATH.stat().st_size > 50000
    assert (DASHBOARD_VENDOR_DIR / "plotly.min.js").exists() and (DASHBOARD_VENDOR_DIR / "plotly.min.js").stat().st_size > 1_000_000


def test_real_regulatory_csvs_and_sql_views():
    assert CPUC_CSV_PATH.exists() and CPUC_CSV_PATH.stat().st_size > 500
    assert DMV_CSV_PATH.exists() and DMV_CSV_PATH.stat().st_size > 300

    dmv_csv = pd.read_csv(DMV_CSV_PATH)
    assert set(dmv_csv["operator_short"]) == {"Zoox", "Waymo"}
    assert set(dmv_csv["report_year"]) == {2021, 2022, 2023, 2024}

    cpuc_csv = pd.read_csv(CPUC_CSV_PATH)
    assert len(cpuc_csv) >= 40
    assert "Month" in cpuc_csv.columns

    payload = json.loads(DASHBOARD_JSON_PATH.read_text(encoding="utf-8"))
    reg = payload["regulatory_benchmark"]
    assert reg["headlines"]["zoox_2024_drivered_miles"] == 951871
    assert reg["headlines"]["zoox_2024_driverless_miles"] == 37804

    if SQLITE_DB_PATH.exists():
        conn = sqlite3.connect(str(SQLITE_DB_PATH))
        try:
            v_dmv = pd.read_sql_query("SELECT * FROM v_ca_dmv_zoox_vs_waymo", conn)
            v_cpuc = pd.read_sql_query("SELECT * FROM v_ca_cpuc_operator_summary", conn)
        finally:
            conn.close()

        assert len(v_dmv) == 8
        assert len(v_cpuc) == 1
        assert abs(v_cpuc.loc[0, "cumulative_passenger_miles"] - reg["headlines"]["cpuc_cumulative_passenger_miles"]) < 1.0
        assert abs(v_cpuc.loc[0, "cumulative_passenger_km"] - reg["headlines"]["cpuc_cumulative_passenger_km"]) < 1.0
