"""Counterfactual Depot Optimization & What-If Simulator Engine.

Computes defensible projected improvements under 4 non-overlapping operational levers:
  1. parts_intake_reduction      : Pre-positioned spares + bay triage -> cuts parts_wait & intake_queue
  2. calibration_diag_reduction  : Automated sensor rig & log triage -> cuts calibration_qa & diagnostics
  3. fault_freq_reduction        : Predictive telemetry & OTA stability -> reduces corrective WO count
  4. dispatch_staging_reduction  : Smart charger scheduling & staging -> cuts late/missed dispatch events

Safeguards:
  - Strictly floors active repair/diagnostic/calibration times at physical minimums (no zeroing out work).
  - Applies multiplicative non-overlapping survival logic when reducing both fault frequency and TAT.
  - Uses 300-iteration bootstrap resampling across vehicles to produce 95% confidence intervals.
  - Exports compact per-depot parameters so the browser JS simulator reproduces Python outputs exactly.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from src.config import (
    LAGGING_DEPOT_IDS,
    OPERATING_WINDOW_HRS,
    OPTIMIZATION_SCENARIOS,
    RANDOM_SEED,
    SIM_DAYS,
)


# Physical minimum fraction retained for active work stages
MIN_DIAG_CALIB_RETENTION = 0.35


def _build_depot_baseline_params(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
) -> Dict[str, dict]:
    """Compute exact additive per-depot baseline quantities used by both Python & JS simulators."""
    params: Dict[str, dict] = {}
    for depot_id in sorted(daily_df["depot_id"].unique()):
        ds = daily_df[daily_df["depot_id"] == depot_id]
        wo = wo_df[wo_df["depot_id"] == depot_id]
        wo_c = wo[wo["work_order_type"] == "Unscheduled Corrective"]
        wo_p = wo[wo["work_order_type"] == "Scheduled PM"]
        dp = dispatch_df[dispatch_df["depot_id"] == depot_id]

        total_hours = float(len(ds) * 24.0)
        vehicle_count = int(ds["vehicle_id"].nunique())
        ready_hrs = float((ds["active_service_hrs"] + ds["idle_ready_hrs"]).sum())
        active_hrs = float(ds["active_service_hrs"].sum())
        charging_hrs = float(ds["charging_turnaround_hrs"].sum())
        unsched_dt_hrs = float(ds["unscheduled_downtime_hrs"].sum())
        pm_dt_hrs = float(ds["scheduled_pm_hrs"].sum())

        # Exact stage totals across corrective vs PM work orders
        c_count = float(len(wo_c))
        p_count = float(len(wo_p))
        c_intake = float(wo_c["intake_queue_hrs"].sum())
        c_parts = float(wo_c["parts_wait_hrs"].sum())
        c_diag = float(wo_c["diagnostics_hrs"].sum())
        c_calib = float(wo_c["calibration_qa_hrs"].sum())
        c_repair = float(wo_c["active_repair_hrs"].sum())

        p_intake = float(wo_p["intake_queue_hrs"].sum())
        p_parts = float(wo_p["parts_wait_hrs"].sum())
        p_diag = float(wo_p["diagnostics_hrs"].sum())
        p_calib = float(wo_p["calibration_qa_hrs"].sum())
        p_repair = float(wo_p["active_repair_hrs"].sum())

        # Dispatch counts & addressable root causes
        n_dsp = float(len(dp))
        n_ontime = float((dp["status"] == "On-Time").sum())
        n_late_missed = float((dp["status"] != "On-Time").sum())
        # Root causes directly influenced by smart charger scheduling & staging orchestration
        staging_causes = {
            "Charging Queue Delay",
            "Bay/Staging Congestion",
        }
        n_staging_fail = float(dp["delay_root_cause"].isin(staging_causes).sum())
        n_maint_fail = float((dp["delay_root_cause"] == "Late Return from Maintenance").sum())

        params[depot_id] = {
            "depot_id": depot_id,
            "vehicle_count": vehicle_count,
            "vehicle_days": int(len(ds)),
            "total_hours": round(total_hours, 4),
            "ready_hrs": round(ready_hrs, 4),
            "active_hrs": round(active_hrs, 4),
            "charging_hrs": round(charging_hrs, 4),
            "unsched_dt_hrs": round(unsched_dt_hrs, 4),
            "pm_dt_hrs": round(pm_dt_hrs, 4),
            "c_count": round(c_count, 2),
            "p_count": round(p_count, 2),
            "c_intake": round(c_intake, 4),
            "c_parts": round(c_parts, 4),
            "c_diag": round(c_diag, 4),
            "c_calib": round(c_calib, 4),
            "c_repair": round(c_repair, 4),
            "p_intake": round(p_intake, 4),
            "p_parts": round(p_parts, 4),
            "p_diag": round(p_diag, 4),
            "p_calib": round(p_calib, 4),
            "p_repair": round(p_repair, 4),
            "n_dsp": round(n_dsp, 2),
            "n_ontime": round(n_ontime, 2),
            "n_late_missed": round(n_late_missed, 2),
            "n_staging_fail": round(n_staging_fail, 2),
            "n_maint_fail": round(n_maint_fail, 2),
        }
    return params


def evaluate_counterfactual_from_params(
    depot_params: Dict[str, dict],
    parts_intake_reduction: float,
    calibration_diag_reduction: float,
    fault_freq_reduction: float,
    dispatch_staging_reduction: float,
    target_depot_ids: List[str] | None = None,
) -> dict:
    """Deterministic closed-form evaluation identical to browser JS implementation."""
    target_set = set(target_depot_ids) if target_depot_ids is not None else set(depot_params.keys())

    tot_hours = 0.0
    tot_ready_base = 0.0
    tot_ready_new = 0.0
    tot_dt_base = 0.0
    tot_dt_new = 0.0

    tot_c_count_base = 0.0
    tot_c_count_new = 0.0
    tot_c_tat_base = 0.0
    tot_c_tat_new = 0.0

    tot_wo_count_base = 0.0
    tot_wo_count_new = 0.0
    tot_wo_tat_base = 0.0
    tot_wo_tat_new = 0.0

    tot_dsp = 0.0
    tot_ontime_base = 0.0
    tot_ontime_new = 0.0

    per_depot = []
    for did, p in depot_params.items():
        apply = did in target_set
        pi_red = parts_intake_reduction if apply else 0.0
        cd_red = min(calibration_diag_reduction, 1.0 - MIN_DIAG_CALIB_RETENTION) if apply else 0.0
        ff_red = fault_freq_reduction if apply else 0.0
        ds_red = dispatch_staging_reduction if apply else 0.0

        # Non-overlapping survival factors for corrective work orders
        c_surv = 1.0 - ff_red
        c_count_new = p["c_count"] * c_surv
        c_tat_base = p["c_intake"] + p["c_parts"] + p["c_diag"] + p["c_calib"] + p["c_repair"]
        c_tat_per_wo_new = (
            (p["c_intake"] + p["c_parts"]) * (1.0 - pi_red)
            + (p["c_diag"] + p["c_calib"]) * (1.0 - cd_red)
            + p["c_repair"]
        )
        c_tat_new = c_tat_per_wo_new * c_surv

        # Scheduled PM keeps frequency (1.0), improves turnaround stages only
        p_tat_base = p["p_intake"] + p["p_parts"] + p["p_diag"] + p["p_calib"] + p["p_repair"]
        p_tat_new = (
            (p["p_intake"] + p["p_parts"]) * (1.0 - pi_red)
            + (p["p_diag"] + p["p_calib"]) * (1.0 - cd_red)
            + p["p_repair"]
        )

        # Scale daily-clipped downtime strictly by relative ratio of WO hours
        # so exact reconciliation with daily_status holds at baseline (ratio == 1.0)
        c_ratio = (c_tat_new / c_tat_base) if c_tat_base > 0 else 1.0
        p_ratio = (p_tat_new / p_tat_base) if p_tat_base > 0 else 1.0

        u_dt_new = p["unsched_dt_hrs"] * c_ratio
        pm_dt_new = p["pm_dt_hrs"] * p_ratio
        dt_base = p["unsched_dt_hrs"] + p["pm_dt_hrs"]
        dt_new = u_dt_new + pm_dt_new
        hrs_recovered = max(0.0, dt_base - dt_new)

        ready_base = p["ready_hrs"]
        ready_new = min(p["total_hours"] - dt_new, ready_base + hrs_recovered)

        # Dispatch improvement:
        # 1) Direct charger/staging reduction on n_staging_fail
        # 2) Indirect maintenance-clearance improvement proportional to unscheduled DT reduction
        indirect_maint_red = min(0.65, (1.0 - c_ratio) * 0.90) if apply else 0.0
        failures_avoided = p["n_staging_fail"] * ds_red + p["n_maint_fail"] * indirect_maint_red
        ontime_new = min(p["n_dsp"], p["n_ontime"] + failures_avoided)

        # Depot-level summary row
        d_ready_base_pct = ready_base / p["total_hours"] * 100.0
        d_ready_new_pct = ready_new / p["total_hours"] * 100.0
        d_mttr_base = (c_tat_base / p["c_count"]) if p["c_count"] > 0 else 0.0
        d_mttr_new = (c_tat_new / c_count_new) if c_count_new > 0 else 0.0
        d_otd_base = (p["n_ontime"] / p["n_dsp"] * 100.0) if p["n_dsp"] > 0 else 0.0
        d_otd_new = (ontime_new / p["n_dsp"] * 100.0) if p["n_dsp"] > 0 else 0.0

        per_depot.append(
            {
                "depot_id": did,
                "targeted": apply,
                "readiness_base_pct": round(d_ready_base_pct, 2),
                "readiness_new_pct": round(d_ready_new_pct, 2),
                "readiness_delta_pp": round(d_ready_new_pct - d_ready_base_pct, 2),
                "mttr_base_hrs": round(d_mttr_base, 3),
                "mttr_new_hrs": round(d_mttr_new, 3),
                "mttr_delta_hrs": round(d_mttr_new - d_mttr_base, 3),
                "ontime_base_pct": round(d_otd_base, 2),
                "ontime_new_pct": round(d_otd_new, 2),
                "ontime_delta_pp": round(d_otd_new - d_otd_base, 2),
                "downtime_hrs_recovered": round(hrs_recovered, 1),
            }
        )

        tot_hours += p["total_hours"]
        tot_ready_base += ready_base
        tot_ready_new += ready_new
        tot_dt_base += dt_base
        tot_dt_new += dt_new
        tot_c_count_base += p["c_count"]
        tot_c_count_new += c_count_new
        tot_c_tat_base += c_tat_base
        tot_c_tat_new += c_tat_new
        tot_wo_count_base += p["c_count"] + p["p_count"]
        tot_wo_count_new += c_count_new + p["p_count"]
        tot_wo_tat_base += c_tat_base + p_tat_base
        tot_wo_tat_new += c_tat_new + p_tat_new
        tot_dsp += p["n_dsp"]
        tot_ontime_base += p["n_ontime"]
        tot_ontime_new += ontime_new

    readiness_base = (tot_ready_base / tot_hours * 100.0) if tot_hours > 0 else 0.0
    readiness_new = (tot_ready_new / tot_hours * 100.0) if tot_hours > 0 else 0.0
    mttr_base = (tot_c_tat_base / tot_c_count_base) if tot_c_count_base > 0 else 0.0
    mttr_new = (tot_c_tat_new / tot_c_count_new) if tot_c_count_new > 0 else 0.0
    tat_base = (tot_wo_tat_base / tot_wo_count_base) if tot_wo_count_base > 0 else 0.0
    tat_new = (tot_wo_tat_new / tot_wo_count_new) if tot_wo_count_new > 0 else 0.0
    dt_recovered_180d = tot_dt_base - tot_dt_new
    annualized_hrs_unlocked = dt_recovered_180d * (365.0 / SIM_DAYS)
    equiv_ready_vehicles = dt_recovered_180d / (SIM_DAYS * 24.0)
    otd_base = (tot_ontime_base / tot_dsp * 100.0) if tot_dsp > 0 else 0.0
    otd_new = (tot_ontime_new / tot_dsp * 100.0) if tot_dsp > 0 else 0.0

    # Individual lever marginal attribution (non-overlapping approximate waterfall)
    levers = [
        ("Parts & Intake Triage", parts_intake_reduction, 0.0, 0.0, 0.0),
        ("Auto-Calib & Diagnostics", 0.0, calibration_diag_reduction, 0.0, 0.0),
        ("Predictive Telemetry / OTA", 0.0, 0.0, fault_freq_reduction, 0.0),
    ]
    lever_hrs = {}
    if any(x > 0 for x in (parts_intake_reduction, calibration_diag_reduction, fault_freq_reduction)):
        # Run sequential attribution in logical order so steps sum exactly to dt_recovered_180d
        prev = 0.0
        cum_pi = cum_cd = cum_ff = 0.0
        for name, dpi, dcd, dff, _ in levers:
            cum_pi += dpi
            cum_cd += dcd
            cum_ff += dff
            res = evaluate_step_hours(depot_params, cum_pi, cum_cd, cum_ff, target_set)
            lever_hrs[name] = round(res - prev, 1)
            prev = res
    else:
        for name, *_ in levers:
            lever_hrs[name] = 0.0

    return {
        "readiness_base_pct": round(readiness_base, 2),
        "readiness_new_pct": round(readiness_new, 2),
        "readiness_delta_pp": round(readiness_new - readiness_base, 2),
        "mttr_base_hrs": round(mttr_base, 3),
        "mttr_new_hrs": round(mttr_new, 3),
        "mttr_delta_hrs": round(mttr_new - mttr_base, 3),
        "mttr_reduction_pct": round((mttr_base - mttr_new) / mttr_base * 100.0, 2) if mttr_base > 0 else 0.0,
        "tat_base_hrs": round(tat_base, 3),
        "tat_new_hrs": round(tat_new, 3),
        "tat_delta_hrs": round(tat_new - tat_base, 3),
        "downtime_base_hrs": round(tot_dt_base, 1),
        "downtime_new_hrs": round(tot_dt_new, 1),
        "downtime_hrs_recovered": round(dt_recovered_180d, 1),
        "downtime_reduction_pct": round(dt_recovered_180d / tot_dt_base * 100.0, 2) if tot_dt_base > 0 else 0.0,
        "annualized_hrs_unlocked": round(annualized_hrs_unlocked, 0),
        "equiv_ready_vehicles": round(equiv_ready_vehicles, 2),
        "ontime_base_pct": round(otd_base, 2),
        "ontime_new_pct": round(otd_new, 2),
        "ontime_delta_pp": round(otd_new - otd_base, 2),
        "lever_hours_recovered": lever_hrs,
        "per_depot": per_depot,
    }


def evaluate_step_hours(
    depot_params: Dict[str, dict],
    pi: float,
    cd: float,
    ff: float,
    target_set: set,
) -> float:
    """Helper returning cumulative downtime hours recovered for sequential waterfall."""
    recovered = 0.0
    for did, p in depot_params.items():
        if did not in target_set:
            continue
        cd_eff = min(cd, 1.0 - MIN_DIAG_CALIB_RETENTION)
        c_base = p["c_intake"] + p["c_parts"] + p["c_diag"] + p["c_calib"] + p["c_repair"]
        c_new = (
            (p["c_intake"] + p["c_parts"]) * (1.0 - pi)
            + (p["c_diag"] + p["c_calib"]) * (1.0 - cd_eff)
            + p["c_repair"]
        ) * (1.0 - ff)
        p_base = p["p_intake"] + p["p_parts"] + p["p_diag"] + p["p_calib"] + p["p_repair"]
        p_new = (
            (p["p_intake"] + p["p_parts"]) * (1.0 - pi)
            + (p["p_diag"] + p["p_calib"]) * (1.0 - cd_eff)
            + p["p_repair"]
        )
        u_new = p["unsched_dt_hrs"] * (c_new / c_base if c_base > 0 else 1.0)
        pm_new = p["pm_dt_hrs"] * (p_new / p_base if p_base > 0 else 1.0)
        recovered += max(0.0, (p["unsched_dt_hrs"] + p["pm_dt_hrs"]) - (u_new + pm_new))
    return recovered


def _bootstrap_scenario_ci(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
    scenario_cfg: dict,
    target_depot_ids: List[str] | None = None,
    n_boot: int = 300,
    seed: int = RANDOM_SEED,
) -> dict:
    """Cluster-bootstrap across the 200 vehicles for 95% CIs on Readiness lift & hrs unlocked."""
    rng = np.random.default_rng(seed)
    target_set = set(target_depot_ids) if target_depot_ids is not None else set(daily_df["depot_id"].unique())

    # Pre-aggregate per vehicle (200 rows) for fast vectorized bootstrap
    ds_v = daily_df.groupby(["vehicle_id", "depot_id"], as_index=False).agg(
        total_hours=("active_service_hrs", lambda x: len(x) * 24.0),
        ready_hrs=("active_service_hrs", lambda x: 0.0),
        unsched_dt=("unscheduled_downtime_hrs", "sum"),
        pm_dt=("scheduled_pm_hrs", "sum"),
    )
    ds_v["ready_hrs"] = (
        daily_df.groupby(["vehicle_id", "depot_id"], as_index=False)["active_service_hrs"].sum()["active_service_hrs"]
        + daily_df.groupby(["vehicle_id", "depot_id"], as_index=False)["idle_ready_hrs"].sum()["idle_ready_hrs"]
    )

    wo_c = wo_df[wo_df["work_order_type"] == "Unscheduled Corrective"]
    wo_p = wo_df[wo_df["work_order_type"] == "Scheduled PM"]

    c_v = wo_c.groupby("vehicle_id").agg(
        c_n=("total_tat_hrs", "count"),
        c_wait=("nva_wait_hrs", "sum"),
        c_dc=("diagnostics_hrs", "sum"),
        c_cal=("calibration_qa_hrs", "sum"),
        c_rep=("active_repair_hrs", "sum"),
        c_tot=("total_tat_hrs", "sum"),
    )
    c_v["c_dc"] = c_v["c_dc"] + c_v["c_cal"]
    c_v = c_v.drop(columns=["c_cal"])

    p_v = wo_p.groupby("vehicle_id").agg(
        p_wait=("nva_wait_hrs", "sum"),
        p_dc=("diagnostics_hrs", "sum"),
        p_cal=("calibration_qa_hrs", "sum"),
        p_rep=("active_repair_hrs", "sum"),
        p_tot=("total_tat_hrs", "sum"),
    )
    p_v["p_dc"] = p_v["p_dc"] + p_v["p_cal"]
    p_v = p_v.drop(columns=["p_cal"])

    dp_v = dispatch_df.groupby("vehicle_id").agg(
        n_dsp=("dispatch_id", "count"),
        n_ot=("status", lambda s: (s == "On-Time").sum()),
        n_stg=("delay_root_cause", lambda s: s.isin({
            "Charging Queue Delay",
            "Bay/Staging Congestion",
            "Pre-Trip Sensor Calibration Fail",
            "Software OTA Hold",
        }).sum()),
        n_mnt=("delay_root_cause", lambda s: (s == "Late Return from Maintenance").sum()),
    )

    vdf = ds_v.set_index("vehicle_id").join([c_v, p_v, dp_v]).fillna(0.0).reset_index()
    targeted = vdf["depot_id"].isin(target_set).to_numpy()

    pi = np.where(targeted, scenario_cfg["parts_intake_reduction"], 0.0)
    cd = np.where(targeted, min(scenario_cfg["calibration_diag_reduction"], 1.0 - MIN_DIAG_CALIB_RETENTION), 0.0)
    ff = np.where(targeted, scenario_cfg["fault_freq_reduction"], 0.0)
    ds_r = np.where(targeted, scenario_cfg["dispatch_staging_reduction"], 0.0)

    c_tot = vdf["c_tot"].to_numpy()
    c_new = (vdf["c_wait"].to_numpy() * (1 - pi) + vdf["c_dc"].to_numpy() * (1 - cd) + vdf["c_rep"].to_numpy()) * (1 - ff)
    c_ratio = np.where(c_tot > 0, c_new / np.where(c_tot > 0, c_tot, 1.0), 1.0)

    p_tot = vdf["p_tot"].to_numpy()
    p_new = vdf["p_wait"].to_numpy() * (1 - pi) + vdf["p_dc"].to_numpy() * (1 - cd) + vdf["p_rep"].to_numpy()
    p_ratio = np.where(p_tot > 0, p_new / np.where(p_tot > 0, p_tot, 1.0), 1.0)

    u_dt = vdf["unsched_dt"].to_numpy()
    pm_dt = vdf["pm_dt"].to_numpy()
    dt_base_v = u_dt + pm_dt
    dt_new_v = u_dt * c_ratio + pm_dt * p_ratio
    rec_v = np.maximum(0.0, dt_base_v - dt_new_v)
    tot_h_v = vdf["total_hours"].to_numpy()

    indirect = np.where(targeted, np.minimum(0.65, (1.0 - c_ratio) * 0.90), 0.0)
    ot_gain_v = vdf["n_stg"].to_numpy() * ds_r + vdf["n_mnt"].to_numpy() * indirect
    dsp_v = vdf["n_dsp"].to_numpy()

    n_v = len(vdf)
    ann_hrs_samples = np.empty(n_boot)
    ready_pp_samples = np.empty(n_boot)
    otd_pp_samples = np.empty(n_boot)

    for i in range(n_boot):
        idx = rng.integers(0, n_v, size=n_v)
        rec_sum = rec_v[idx].sum()
        ann_hrs_samples[i] = rec_sum * (365.0 / SIM_DAYS)
        ready_pp_samples[i] = rec_sum / tot_h_v[idx].sum() * 100.0
        otd_pp_samples[i] = ot_gain_v[idx].sum() / dsp_v[idx].sum() * 100.0

    return {
        "readiness_delta_pp_ci95": [round(float(np.percentile(ready_pp_samples, 2.5)), 2), round(float(np.percentile(ready_pp_samples, 97.5)), 2)],
        "annualized_hrs_ci95": [round(float(np.percentile(ann_hrs_samples, 2.5)), 0), round(float(np.percentile(ann_hrs_samples, 97.5)), 0)],
        "ontime_delta_pp_ci95": [round(float(np.percentile(otd_pp_samples, 2.5)), 2), round(float(np.percentile(otd_pp_samples, 97.5)), 2)],
    }


def build_simulator_payload(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
) -> dict:
    """Build complete optimization & browser simulator payload with bootstrap CIs."""
    depot_params = _build_depot_baseline_params(daily_df, wo_df, dispatch_df)

    network_scenarios = {}
    lagging_scenarios = {}
    for key, cfg in OPTIMIZATION_SCENARIOS.items():
        res_net = evaluate_counterfactual_from_params(
            depot_params,
            cfg["parts_intake_reduction"],
            cfg["calibration_diag_reduction"],
            cfg["fault_freq_reduction"],
            cfg["dispatch_staging_reduction"],
            target_depot_ids=None,
        )
        ci_net = _bootstrap_scenario_ci(daily_df, wo_df, dispatch_df, cfg, target_depot_ids=None)
        network_scenarios[key] = {"label": cfg["label"], "levers": cfg, **res_net, **ci_net}

        res_lag = evaluate_counterfactual_from_params(
            depot_params,
            cfg["parts_intake_reduction"],
            cfg["calibration_diag_reduction"],
            cfg["fault_freq_reduction"],
            cfg["dispatch_staging_reduction"],
            target_depot_ids=LAGGING_DEPOT_IDS,
        )
        ci_lag = _bootstrap_scenario_ci(daily_df, wo_df, dispatch_df, cfg, target_depot_ids=LAGGING_DEPOT_IDS)
        lagging_scenarios[key] = {"label": cfg["label"], "levers": cfg, **res_lag, **ci_lag}

    return {
        "lagging_depot_ids": LAGGING_DEPOT_IDS,
        "min_diag_calib_retention": MIN_DIAG_CALIB_RETENTION,
        "sim_days": SIM_DAYS,
        "operating_window_hrs": OPERATING_WINDOW_HRS,
        "depot_params": depot_params,
        "presets": OPTIMIZATION_SCENARIOS,
        "scenarios_network": network_scenarios,
        "scenarios_lagging": lagging_scenarios,
    }
