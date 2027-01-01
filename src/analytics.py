"""Core analytics engine computing all 7 Fleet Readiness & Depot KPIs.

Outputs a comprehensive JSON payload (and JS wrapper for zero-server file:// dashboards)
supporting instant cross-filtering by:
  - Date window: full_180d, last_90d, last_30d
  - Depot: ALL or any individual depot_id
"""

from __future__ import annotations

import json
import sqlite3
from hashlib import sha256

from src.config import SQLITE_DB_PATH, RANDOM_SEED
from src.launch import launch_analysis, target_score
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from src.config import (
    COMPOSITE_WEIGHTS,
    DASHBOARD_JS_PATH,
    DASHBOARD_JSON_PATH,
    DASHBOARD_PUBLIC_JSON_PATH,
    DATA_RAW_DIR,
    LAGGING_DEPOT_IDS,
    OPERATING_WINDOW_HRS,
    SHIFTS,
    SIM_DAYS,
    TARGETS,
    ensure_directories,
)
from src.regulatory_benchmark import build_regulatory_benchmark_payload
from src.simulator_model import build_simulator_payload


WINDOWS = [
    ("full_180d", "Full 180 Days", 180),
    ("last_90d", "Last 90 Days", 90),
    ("last_30d", "Last 30 Days", 30),
]

STAGE_DEFS = [
    ("intake_queue_hrs", "Intake & Bay Queue", "NVA Wait", "#f59e0b"),
    ("diagnostics_hrs", "Diagnostics & Log Triage", "Active Work", "#2563eb"),
    ("parts_wait_hrs", "Parts & Spares Wait", "NVA Wait", "#ef4444"),
    ("active_repair_hrs", "Active Repair / Swap", "Active Work", "#0f766e"),
    ("calibration_qa_hrs", "AV Sensor Calib & QA", "Active Work", "#7c3aed"),
]


def _filter_by_window(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
    days: int,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str, str]:
    max_date = pd.to_datetime(daily_df["date"]).max()
    min_date = max_date - pd.Timedelta(days=days - 1)
    min_str = min_date.strftime("%Y-%m-%d")
    max_str = max_date.strftime("%Y-%m-%d")

    ds = daily_df[daily_df["date"] >= min_str].copy()
    wo = wo_df[wo_df["opened_date"] >= min_str].copy()
    dp = dispatch_df[dispatch_df["date"] >= min_str].copy()
    return ds, wo, dp, min_str, max_str


def _compute_kpi_summary(
    ds: pd.DataFrame,
    wo: pd.DataFrame,
    dp: pd.DataFrame,
    depots_df: pd.DataFrame | None = None,
) -> dict:
    """Compute all 7 core KPIs for a given slice of daily, work-order, and dispatch rows."""
    n_vdays = len(ds)
    n_vehicles = int(ds["vehicle_id"].nunique())
    total_hrs = n_vdays * 24.0

    active_hrs = float(ds["active_service_hrs"].sum())
    idle_ready_hrs = float(ds["idle_ready_hrs"].sum())
    charging_hrs = float(ds["charging_turnaround_hrs"].sum())
    unsched_dt_hrs = float(ds["unscheduled_downtime_hrs"].sum())
    pm_dt_hrs = float(ds["scheduled_pm_hrs"].sum())
    total_dt_hrs = unsched_dt_hrs + pm_dt_hrs

    readiness_pct = (active_hrs + idle_ready_hrs) / total_hrs * 100.0 if total_hrs else 0.0
    pre_shift_pct = float(ds["pre_shift_ready"].mean() * 100.0) if n_vdays else 0.0
    utilization_pct = active_hrs / (n_vdays * OPERATING_WINDOW_HRS) * 100.0 if n_vdays else 0.0
    ready_util_pct = active_hrs / (active_hrs + idle_ready_hrs) * 100.0 if (active_hrs + idle_ready_hrs) else 0.0
    downtime_pct = total_dt_hrs / total_hrs * 100.0 if total_hrs else 0.0
    unsched_dt_pct = unsched_dt_hrs / total_hrs * 100.0 if total_hrs else 0.0
    pm_dt_pct = pm_dt_hrs / total_hrs * 100.0 if total_hrs else 0.0

    wo_c = wo[wo["work_order_type"] == "Unscheduled Corrective"]
    wo_p = wo[wo["work_order_type"] == "Scheduled PM"]

    corrective_mttr = float(wo_c["total_tat_hrs"].mean()) if len(wo_c) else 0.0
    corrective_mttr_p50 = float(wo_c["total_tat_hrs"].median()) if len(wo_c) else 0.0
    corrective_mttr_p90 = float(wo_c["total_tat_hrs"].quantile(0.90)) if len(wo_c) else 0.0
    corrective_active_mttr = float(wo_c["active_mttr_hrs"].mean()) if len(wo_c) else 0.0

    maint_tat = float(wo["total_tat_hrs"].mean()) if len(wo) else 0.0
    maint_tat_p50 = float(wo["total_tat_hrs"].median()) if len(wo) else 0.0
    maint_tat_p90 = float(wo["total_tat_hrs"].quantile(0.90)) if len(wo) else 0.0

    tot_wo_tat = float(wo["total_tat_hrs"].sum()) if len(wo) else 0.0
    tot_wo_active = float(wo["active_mttr_hrs"].sum()) if len(wo) else 0.0
    tot_wo_nva = float(wo["nva_wait_hrs"].sum()) if len(wo) else 0.0
    pce_pct = (tot_wo_active / tot_wo_tat * 100.0) if tot_wo_tat else 0.0
    nva_pct = (tot_wo_nva / tot_wo_tat * 100.0) if tot_wo_tat else 0.0
    parts_delayed_pct = float(wo["parts_delayed"].mean() * 100.0) if len(wo) else 0.0

    n_dsp = len(dp)
    ontime_pct = float((dp["status"] == "On-Time").mean() * 100.0) if n_dsp else 0.0
    late_pct = float((dp["status"] == "Late").mean() * 100.0) if n_dsp else 0.0
    missed_pct = float((dp["status"] == "Missed").mean() * 100.0) if n_dsp else 0.0
    avg_delay_mins = float(dp["dispatch_delay_mins"].mean()) if n_dsp else 0.0
    delayed_only = dp[dp["status"] != "On-Time"]
    avg_delayed_only_mins = float(delayed_only["dispatch_delay_mins"].mean()) if delayed_only["dispatch_delay_mins"].notna().any() else 0.0

    # Days covered in slice
    n_days = max(1, int(ds["date"].nunique()))
    bay_saturation_pct = 0.0
    charger_saturation_pct = 0.0
    if depots_df is not None and len(depots_df) > 0:
        d_ids = set(ds["depot_id"].unique())
        sub_dep = depots_df[depots_df["depot_id"].isin(d_ids)]
        total_bays = float(sub_dep["maintenance_bays"].sum())
        total_chargers = float(sub_dep["dc_fast_chargers"].sum())
        # Effective operational capacity factor (16h bay shift / 14h active charging window)
        bay_cap_hrs = total_bays * n_days * 16.0
        charger_cap_hrs = total_chargers * n_days * 14.0
        bay_saturation_pct = (total_dt_hrs / bay_cap_hrs * 100.0) if bay_cap_hrs else 0.0
        charger_saturation_pct = (charging_hrs / charger_cap_hrs * 100.0) if charger_cap_hrs else 0.0

    return {
        "vehicle_count": n_vehicles,
        "vehicle_days": n_vdays,
        "days_covered": n_days,
        "readiness_rate_pct": round(readiness_pct, 2),
        "pre_shift_ready_pct": round(pre_shift_pct, 2),
        "fleet_utilization_pct": round(utilization_pct, 2),
        "ready_fleet_utilization_pct": round(ready_util_pct, 2),
        "corrective_mttr_hrs": round(corrective_mttr, 3),
        "corrective_mttr_p50_hrs": round(corrective_mttr_p50, 3),
        "corrective_mttr_p90_hrs": round(corrective_mttr_p90, 3),
        "corrective_active_mttr_hrs": round(corrective_active_mttr, 3),
        "maint_tat_hrs": round(maint_tat, 3),
        "maint_tat_p50_hrs": round(maint_tat_p50, 3),
        "maint_tat_p90_hrs": round(maint_tat_p90, 3),
        "total_downtime_hrs": round(total_dt_hrs, 1),
        "unscheduled_downtime_hrs": round(unsched_dt_hrs, 1),
        "scheduled_pm_hrs": round(pm_dt_hrs, 1),
        "downtime_pct": round(downtime_pct, 2),
        "unscheduled_downtime_pct": round(unsched_dt_pct, 2),
        "scheduled_pm_pct": round(pm_dt_pct, 2),
        "downtime_hrs_per_vehicle_month": round(total_dt_hrs / max(1, n_vehicles) * (30.0 / n_days), 2),
        "charging_hrs": round(charging_hrs, 1),
        "avg_active_hrs_day": round(active_hrs / max(1, n_vdays), 2),
        "avg_idle_ready_hrs_day": round(idle_ready_hrs / max(1, n_vdays), 2),
        "avg_charging_hrs_day": round(charging_hrs / max(1, n_vdays), 2),
        "avg_unsched_dt_hrs_day": round(unsched_dt_hrs / max(1, n_vdays), 2),
        "avg_pm_hrs_day": round(pm_dt_hrs / max(1, n_vdays), 2),
        "total_revenue_km": round(float(ds["revenue_km"].sum()), 0),
        "total_work_orders": int(len(wo)),
        "corrective_work_orders": int(len(wo_c)),
        "pm_work_orders": int(len(wo_p)),
        "faults_per_1k_km": round(len(wo_c) / max(1.0, float(ds["revenue_km"].sum())) * 1000.0, 2),
        "pce_pct": round(pce_pct, 2),
        "nva_pct": round(nva_pct, 2),
        "parts_delayed_wo_pct": round(parts_delayed_pct, 2),
        "total_dispatches": int(n_dsp),
        "ontime_dispatch_pct": round(ontime_pct, 2),
        "late_dispatch_pct": round(late_pct, 2),
        "missed_dispatch_pct": round(missed_pct, 2),
        "avg_dispatch_delay_mins": round(avg_delay_mins, 2),
        "avg_delayed_only_mins": round(avg_delayed_only_mins, 2),
        "bay_saturation_pct": round(bay_saturation_pct, 1),
        "charger_saturation_pct": round(charger_saturation_pct, 1),
    }


def _compute_stage_breakdown(wo: pd.DataFrame) -> List[dict]:
    """Compute 5-stage Maintenance TAT swimlane stats."""
    if len(wo) == 0:
        return []
    total_tat_mean = float(wo["total_tat_hrs"].mean())
    wo_c = wo[wo["work_order_type"] == "Unscheduled Corrective"]
    out = []
    for col, label, classification, color in STAGE_DEFS:
        mean_all = float(wo[col].mean())
        p50_all = float(wo[col].median())
        p90_all = float(wo[col].quantile(0.90))
        mean_corr = float(wo_c[col].mean()) if len(wo_c) else 0.0
        share_pct = (mean_all / total_tat_mean * 100.0) if total_tat_mean else 0.0
        out.append(
            {
                "key": col,
                "label": label,
                "classification": classification,
                "color": color,
                "mean_hrs": round(mean_all, 3),
                "p50_hrs": round(p50_all, 3),
                "p90_hrs": round(p90_all, 3),
                "corrective_mean_hrs": round(mean_corr, 3),
                "total_hrs": round(float(wo[col].sum()), 1),
                "share_of_tat_pct": round(share_pct, 2),
            }
        )
    return out


def _compute_subsystem_pareto(wo: pd.DataFrame) -> List[dict]:
    if len(wo) == 0:
        return []
    grp = wo.groupby(["subsystem", "subsystem_code", "work_order_type"], as_index=False).agg(
        work_orders=("work_order_id", "count"),
        total_downtime_hrs=("total_tat_hrs", "sum"),
        active_hrs=("active_mttr_hrs", "sum"),
        nva_hrs=("nva_wait_hrs", "sum"),
        avg_tat_hrs=("total_tat_hrs", "mean"),
        p90_tat_hrs=("total_tat_hrs", lambda s: float(s.quantile(0.90))),
    )
    grp = grp.sort_values("total_downtime_hrs", ascending=False).reset_index(drop=True)
    tot = float(grp["total_downtime_hrs"].sum())
    grp["share_pct"] = grp["total_downtime_hrs"] / tot * 100.0 if tot else 0.0
    grp["cum_share_pct"] = grp["share_pct"].cumsum()
    rows = []
    for r in grp.itertuples(index=False):
        rows.append(
            {
                "subsystem": r.subsystem,
                "code": r.subsystem_code,
                "work_order_type": r.work_order_type,
                "work_orders": int(r.work_orders),
                "total_downtime_hrs": round(float(r.total_downtime_hrs), 1),
                "active_hrs": round(float(r.active_hrs), 1),
                "nva_hrs": round(float(r.nva_hrs), 1),
                "avg_tat_hrs": round(float(r.avg_tat_hrs), 2),
                "p90_tat_hrs": round(float(r.p90_tat_hrs), 2),
                "share_pct": round(float(r.share_pct), 2),
                "cum_share_pct": round(float(r.cum_share_pct), 2),
            }
        )
    return rows


def _compute_dispatch_by_shift(dp: pd.DataFrame) -> List[dict]:
    if len(dp) == 0:
        return []
    shift_order = [s["shift_name"] for s in SHIFTS]
    out = []
    for shift_name in shift_order:
        sub = dp[dp["shift_name"] == shift_name]
        if len(sub) == 0:
            continue
        out.append(
            {
                "shift_name": shift_name,
                "total_dispatches": int(len(sub)),
                "ontime_pct": round(float((sub["status"] == "On-Time").mean() * 100.0), 2),
                "late_pct": round(float((sub["status"] == "Late").mean() * 100.0), 2),
                "missed_pct": round(float((sub["status"] == "Missed").mean() * 100.0), 2),
                "avg_delay_mins": round(float(sub["dispatch_delay_mins"].mean()) if sub["dispatch_delay_mins"].notna().any() else 0, 2),
            }
        )
    return out


def _compute_root_causes(dp: pd.DataFrame) -> List[dict]:
    delayed = dp[dp["status"] != "On-Time"]
    if len(delayed) == 0:
        return []
    grp = delayed.groupby("delay_root_cause", as_index=False).agg(
        count=("dispatch_id", "count"),
        late_count=("status", lambda s: int((s == "Late").sum())),
        missed_count=("status", lambda s: int((s == "Missed").sum())),
        avg_delay_mins=("dispatch_delay_mins", "mean"),
    )
    grp = grp.sort_values("count", ascending=False)
    tot = float(grp["count"].sum())
    return [
        {
            "cause": r.delay_root_cause,
            "count": int(r.count),
            "late_count": int(r.late_count),
            "missed_count": int(r.missed_count),
            "share_pct": round(float(r.count / tot * 100.0), 2),
            "avg_delay_mins": round(float(r.avg_delay_mins), 1) if pd.notna(r.avg_delay_mins) else None,
        }
        for r in grp.itertuples(index=False)
    ]


def _add_composite_scores(depot_rows: List[dict]) -> List[dict]:
    """Compute min-max normalized 0-100 Composite Depot Performance Index."""
    if not depot_rows:
        return depot_rows

    def _norm(vals: List[float], higher_is_better: bool) -> List[float]:
        lo, hi = min(vals), max(vals)
        if abs(hi - lo) < 1e-9:
            return [80.0 for _ in vals]
        if higher_is_better:
            return [(v - lo) / (hi - lo) * 100.0 for v in vals]
        return [(hi - v) / (hi - lo) * 100.0 for v in vals]

    n_ready = _norm([r["readiness_rate_pct"] for r in depot_rows], True)
    n_mttr = _norm([r["corrective_mttr_hrs"] for r in depot_rows], False)
    n_util = _norm([r["fleet_utilization_pct"] for r in depot_rows], True)
    n_tat = _norm([r["maint_tat_hrs"] for r in depot_rows], False)
    n_dt = _norm([r["downtime_pct"] for r in depot_rows], False)
    n_otd = _norm([r["ontime_dispatch_pct"] for r in depot_rows], True)

    for i, r in enumerate(depot_rows):
        score = (
            COMPOSITE_WEIGHTS["readiness_rate_pct"] * n_ready[i]
            + COMPOSITE_WEIGHTS["corrective_mttr_hrs"] * n_mttr[i]
            + COMPOSITE_WEIGHTS["fleet_utilization_pct"] * n_util[i]
            + COMPOSITE_WEIGHTS["maint_tat_hrs"] * n_tat[i]
            + COMPOSITE_WEIGHTS["downtime_pct"] * n_dt[i]
            + COMPOSITE_WEIGHTS["ontime_dispatch_pct"] * n_otd[i]
        )
        r["composite_score"] = round(score, 1)
        r["target_score"] = target_score(r)
        r["norm_scores"] = {
            "Readiness": round(n_ready[i], 1),
            "MTTR": round(n_mttr[i], 1),
            "Utilization": round(n_util[i], 1),
            "TAT": round(n_tat[i], 1),
            "Low Downtime": round(n_dt[i], 1),
            "On-Time Dispatch": round(n_otd[i], 1),
        }
        if score >= 72:
            r["tier"] = "Leading"
        elif score >= 45:
            r["tier"] = "On Track"
        else:
            r["tier"] = "Needs Action"

    depot_rows.sort(key=lambda x: x["composite_score"], reverse=True)
    for rank, r in enumerate(depot_rows, start=1):
        r["rank"] = rank
    return depot_rows


def _compute_weekly_trends(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
) -> dict:
    """Compute weekly series (overall + per depot) across the full 180-day horizon."""
    # Map opened_date to week_start using daily_df calendar lookup
    date_to_week = daily_df[["date", "week_start"]].drop_duplicates().set_index("date")["week_start"].to_dict()
    wo = wo_df.copy()
    wo["week_start"] = wo["opened_date"].map(date_to_week)

    def _agg_slice(ds_s: pd.DataFrame, wo_s: pd.DataFrame, dp_s: pd.DataFrame) -> dict:
        weeks = sorted(ds_s["week_start"].unique())
        rows = {
            "weeks": [],
            "readiness_pct": [],
            "utilization_pct": [],
            "downtime_pct": [],
            "corrective_mttr_hrs": [],
            "maint_tat_hrs": [],
            "ontime_dispatch_pct": [],
            "active_hrs_day": [],
            "idle_ready_hrs_day": [],
            "charging_hrs_day": [],
            "unsched_dt_hrs_day": [],
            "pm_hrs_day": [],
        }
        for w in weeks:
            dw = ds_s[ds_s["week_start"] == w]
            # Skip tiny partial trailing week (<3 days) so trend lines stay smooth
            if dw["date"].nunique() < 3:
                continue
            ww = wo_s[wo_s["week_start"] == w]
            ww_c = ww[ww["work_order_type"] == "Unscheduled Corrective"]
            pw = dp_s[dp_s["week_start"] == w]
            nv = len(dw)
            th = nv * 24.0
            act = float(dw["active_service_hrs"].sum())
            idl = float(dw["idle_ready_hrs"].sum())
            chg = float(dw["charging_turnaround_hrs"].sum())
            udt = float(dw["unscheduled_downtime_hrs"].sum())
            pdt = float(dw["scheduled_pm_hrs"].sum())

            rows["weeks"].append(w)
            rows["readiness_pct"].append(round((act + idl) / th * 100.0, 2))
            rows["utilization_pct"].append(round(act / (nv * OPERATING_WINDOW_HRS) * 100.0, 2))
            rows["downtime_pct"].append(round((udt + pdt) / th * 100.0, 2))
            rows["corrective_mttr_hrs"].append(round(float(ww_c["total_tat_hrs"].mean()), 2) if len(ww_c) else 0.0)
            rows["maint_tat_hrs"].append(round(float(ww["total_tat_hrs"].mean()), 2) if len(ww) else 0.0)
            rows["ontime_dispatch_pct"].append(round(float((pw["status"] == "On-Time").mean() * 100.0), 2) if len(pw) else 0.0)
            rows["active_hrs_day"].append(round(act / nv, 2))
            rows["idle_ready_hrs_day"].append(round(idl / nv, 2))
            rows["charging_hrs_day"].append(round(chg / nv, 2))
            rows["unsched_dt_hrs_day"].append(round(udt / nv, 2))
            rows["pm_hrs_day"].append(round(pdt / nv, 2))
        return rows

    by_depot = {}
    for did in sorted(daily_df["depot_id"].unique()):
        by_depot[did] = _agg_slice(
            daily_df[daily_df["depot_id"] == did],
            wo[wo["depot_id"] == did],
            dispatch_df[dispatch_df["depot_id"] == did],
        )

    return {"ALL": _agg_slice(daily_df, wo, dispatch_df), "by_depot": by_depot}


def _compute_hardware_gen_stats(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
) -> dict:
    """Compare Gen-3.1 vs Gen-3.2 reliability with Welch's t-test on corrective MTTR."""
    summary = []
    for gen in ["Gen-3.1", "Gen-3.2"]:
        ds = daily_df[daily_df["hardware_gen"] == gen]
        wo = wo_df[wo_df["hardware_gen"] == gen]
        wo_c = wo[wo["work_order_type"] == "Unscheduled Corrective"]
        dp = dispatch_df[dispatch_df["hardware_gen"] == gen]
        nv = len(ds)
        th = nv * 24.0
        ready_pct = float((ds["active_service_hrs"] + ds["idle_ready_hrs"]).sum() / th * 100.0)
        dt_pct = float((ds["unscheduled_downtime_hrs"] + ds["scheduled_pm_hrs"]).sum() / th * 100.0)
        summary.append(
            {
                "hardware_gen": gen,
                "vehicle_count": int(ds["vehicle_id"].nunique()),
                "readiness_rate_pct": round(ready_pct, 2),
                "downtime_pct": round(dt_pct, 2),
                "corrective_work_orders": int(len(wo_c)),
                "faults_per_1k_km": round(len(wo_c) / float(ds["revenue_km"].sum()) * 1000.0, 2),
                "corrective_mttr_hrs": round(float(wo_c["total_tat_hrs"].mean()), 3),
                "ontime_dispatch_pct": round(float((dp["status"] == "On-Time").mean() * 100.0), 2),
            }
        )

    m31 = wo_df[(wo_df["hardware_gen"] == "Gen-3.1") & (wo_df["work_order_type"] == "Unscheduled Corrective")]["total_tat_hrs"]
    m32 = wo_df[(wo_df["hardware_gen"] == "Gen-3.2") & (wo_df["work_order_type"] == "Unscheduled Corrective")]["total_tat_hrs"]
    t_stat, p_val = stats.ttest_ind(m31, m32, equal_var=False)

    # Also test best depot vs worst depot readiness (daily vehicle readiness)
    ds_r = daily_df.copy()
    ds_r["ready_pct"] = (ds_r["active_service_hrs"] + ds_r["idle_ready_hrs"]) / 24.0 * 100.0
    depot_means = ds_r.groupby("depot_id")["ready_pct"].mean().sort_values(ascending=False)
    best_id, worst_id = depot_means.index[0], depot_means.index[-1]
    t_dep, p_dep = stats.ttest_ind(
        ds_r[ds_r["depot_id"] == best_id]["ready_pct"],
        ds_r[ds_r["depot_id"] == worst_id]["ready_pct"],
        equal_var=False,
    )

    return {
        "comparison": summary,
        "gen_mttr_ttest": {
            "t_stat": round(float(t_stat), 3),
            "p_value": float(p_val),
            "diff_hrs": round(float(m31.mean() - m32.mean()), 3),
        },
        "best_vs_worst_readiness_ttest": {
            "best_depot": str(best_id),
            "worst_depot": str(worst_id),
            "best_pct": round(float(depot_means.iloc[0]), 2),
            "worst_pct": round(float(depot_means.iloc[-1]), 2),
            "spread_pp": round(float(depot_means.iloc[0] - depot_means.iloc[-1]), 2),
            "t_stat": round(float(t_dep), 3),
            "p_value": float(p_dep),
        },
    }


def _build_window_slice(
    daily_df: pd.DataFrame,
    wo_df: pd.DataFrame,
    dispatch_df: pd.DataFrame,
    depots_df: pd.DataFrame,
    min_str: str,
    max_str: str,
) -> dict:
    """Build complete cross-filterable payload for one date window."""
    all_kpis = _compute_kpi_summary(daily_df, wo_df, dispatch_df, depots_df)
    all_stages = _compute_stage_breakdown(wo_df)
    all_pareto = _compute_subsystem_pareto(wo_df)
    all_shifts = _compute_dispatch_by_shift(dispatch_df)
    all_causes = _compute_root_causes(dispatch_df)

    depot_rows = []
    by_depot_detail = {}
    for d in depots_df.itertuples(index=False):
        did = d.depot_id
        ds_d = daily_df[daily_df["depot_id"] == did]
        wo_d = wo_df[wo_df["depot_id"] == did]
        dp_d = dispatch_df[dispatch_df["depot_id"] == did]
        d_sub = depots_df[depots_df["depot_id"] == did]

        kpis_d = _compute_kpi_summary(ds_d, wo_d, dp_d, d_sub)
        row = {
            "depot_id": did,
            "depot_name": d.depot_name,
            "market": d.market,
            "city": d.city,
            "archetype": d.archetype,
            "odd_profile": d.odd_profile,
            "maintenance_bays": int(d.maintenance_bays),
            "dc_fast_chargers": int(d.dc_fast_chargers),
            "tech_headcount": int(d.tech_headcount),
            "is_lagging_cohort": did in LAGGING_DEPOT_IDS,
            **kpis_d,
        }
        depot_rows.append(row)
        by_depot_detail[did] = {
            "kpis": row,
            "stages": _compute_stage_breakdown(wo_d),
            "pareto": _compute_subsystem_pareto(wo_d),
            "shifts": _compute_dispatch_by_shift(dp_d),
            "root_causes": _compute_root_causes(dp_d),
        }

    depot_rows = _add_composite_scores(depot_rows)
    # Propagate rank/composite_score/tier back into by_depot_detail
    for row in depot_rows:
        by_depot_detail[row["depot_id"]]["kpis"] = row

    # Shift x Depot matrix for On-Time Dispatch heatmap
    shift_order = [s["shift_name"] for s in SHIFTS]
    depot_order = [r["depot_id"] for r in depot_rows]
    matrix = []
    for sh in shift_order:
        vals = []
        for did in depot_order:
            sub = dispatch_df[(dispatch_df["depot_id"] == did) & (dispatch_df["shift_name"] == sh)]
            vals.append(round(float((sub["status"] == "On-Time").mean() * 100.0), 2) if len(sub) else 0.0)
        matrix.append(vals)

    # Root cause share matrix per depot (for stacked bar)
    cause_order = [c["cause"] for c in all_causes]
    rc_by_depot = []
    for did in depot_order:
        sub_rc = {c["cause"]: c["count"] for c in by_depot_detail[did]["root_causes"]}
        tot_d = sum(sub_rc.values()) or 1
        rc_by_depot.append(
            {
                "depot_id": did,
                "total_delayed": int(sum(sub_rc.values())),
                "counts": {c: int(sub_rc.get(c, 0)) for c in cause_order},
                "shares_pct": {c: round(sub_rc.get(c, 0) / tot_d * 100.0, 2) for c in cause_order},
            }
        )

    readiness_spread = round(
        max(r["readiness_rate_pct"] for r in depot_rows) - min(r["readiness_rate_pct"] for r in depot_rows),
        2,
    )
    score_spread = round(
        max(r["composite_score"] for r in depot_rows) - min(r["composite_score"] for r in depot_rows),
        1,
    )
    all_kpis["depot_readiness_spread_pp"] = readiness_spread
    all_kpis["depot_score_spread"] = score_spread
    all_kpis["best_depot_id"] = depot_rows[0]["depot_id"]
    all_kpis["worst_depot_id"] = depot_rows[-1]["depot_id"]

    return {
        "date_min": min_str,
        "date_max": max_str,
        "network": {
            "kpis": all_kpis,
            "stages": all_stages,
            "pareto": all_pareto,
            "shifts": all_shifts,
            "root_causes": all_causes,
        },
        "depot_scorecard": depot_rows,
        "by_depot": by_depot_detail,
        "shift_depot_heatmap": {
            "shifts": shift_order,
            "depots": depot_order,
            "values": matrix,
        },
        "root_causes_by_depot": {
            "causes": cause_order,
            "depots": depot_order,
            "rows": rc_by_depot,
        },
    }


def run_analytics_and_export() -> dict:
    """Load raw CSVs, compute full analytics + simulator payload, and export JSON/JS."""
    ensure_directories()

    depots_df = pd.read_csv(DATA_RAW_DIR / "depots.csv")
    vehicles_df = pd.read_csv(DATA_RAW_DIR / "vehicles.csv")
    wo_df = pd.read_csv(DATA_RAW_DIR / "maintenance_work_orders.csv")
    daily_df = pd.read_csv(DATA_RAW_DIR / "vehicle_daily_status.csv")
    dispatch_df = pd.read_csv(DATA_RAW_DIR / "dispatch_logs.csv")

    windows_payload = {}
    for w_key, w_label, w_days in WINDOWS:
        ds_w, wo_w, dp_w, min_str, max_str = _filter_by_window(daily_df, wo_df, dispatch_df, w_days)
        windows_payload[w_key] = {
            "label": w_label,
            "days": w_days,
            **_build_window_slice(ds_w, wo_w, dp_w, depots_df, min_str, max_str),
        }

    # Exact data-integrity audit metrics
    daily_sum_err = float(
        (
            daily_df["active_service_hrs"]
            + daily_df["idle_ready_hrs"]
            + daily_df["charging_turnaround_hrs"]
            + daily_df["scheduled_pm_hrs"]
            + daily_df["unscheduled_downtime_hrs"]
            - 24.0
        )
        .abs()
        .max()
    )
    wo_sum_err = float(
        (
            wo_df["intake_queue_hrs"]
            + wo_df["diagnostics_hrs"]
            + wo_df["parts_wait_hrs"]
            + wo_df["active_repair_hrs"]
            + wo_df["calibration_qa_hrs"]
            - wo_df["total_tat_hrs"]
        )
        .abs()
        .max()
    )

    with sqlite3.connect(str(SQLITE_DB_PATH)) as warehouse:
        release_check = {
            "conflicts": warehouse.execute("SELECT COUNT(*) FROM v_release_conflicts").fetchone()[0],
            "bad_status": warehouse.execute("SELECT COUNT(*) FROM v_status_conflicts").fetchone()[0],
            "departures": int(dispatch_df.actual_dispatch_at.notna().sum()),
            "missed": int(dispatch_df.status.eq("Missed").sum()),
            "held": int((dispatch_df.maintenance_hold.eq(1) & dispatch_df.cancelled.eq(0)).sum()),
            "held_missed": int((dispatch_df.maintenance_hold.eq(1) & dispatch_df.cancelled.eq(0)
                                 & dispatch_df.status.eq("Missed")).sum()),
        }
    snapshot = sha256()
    for csv in ("depots", "vehicles", "vehicle_daily_status", "maintenance_work_orders", "dispatch_logs"):
        snapshot.update((DATA_RAW_DIR / (csv + ".csv")).read_bytes())
    payload = {
        "release_audit": release_check,
        "launch": launch_analysis(windows_payload, daily_df, wo_df, dispatch_df),
        "meta": {
            "title": "Fleet Readiness & Depot Performance Dashboard",
            "subtitle": "Autonomous Mobility Fleet Operations · Simulated 200-AV / 6-Depot Dataset",
            "is_simulated": True,
            "snapshot": snapshot.hexdigest()[:12],
            "seed": RANDOM_SEED,
            "sim_days": SIM_DAYS,
            "operating_window_hrs": OPERATING_WINDOW_HRS,
            "vehicle_count": int(len(vehicles_df)),
            "depot_count": int(len(depots_df)),
            "work_order_count": int(len(wo_df)),
            "dispatch_log_count": int(len(dispatch_df)),
            "daily_status_rows": int(len(daily_df)),
            "date_min": str(daily_df["date"].min()),
            "date_max": str(daily_df["date"].max()),
            "daily_24h_max_abs_err": daily_sum_err,
            "wo_tat_max_abs_err": wo_sum_err,
        },
        "targets": TARGETS,
        "depots_meta": depots_df.to_dict(orient="records"),
        "windows": windows_payload,
        "weekly_trends": _compute_weekly_trends(daily_df, wo_df, dispatch_df),
        "hardware_gen": _compute_hardware_gen_stats(daily_df, wo_df, dispatch_df),
        "simulator": build_simulator_payload(daily_df, wo_df, dispatch_df),
        "regulatory_benchmark": build_regulatory_benchmark_payload(),
    }

    json_text = json.dumps(payload, indent=2, allow_nan=False)
    DASHBOARD_JSON_PATH.write_text(json_text, encoding="utf-8")
    DASHBOARD_PUBLIC_JSON_PATH.write_text(json_text, encoding="utf-8")
    DASHBOARD_JS_PATH.write_text(f"window.FLEET_DASHBOARD_DATA = {json_text};\n", encoding="utf-8")

    print(
        f"[analytics] Exported payload -> {DASHBOARD_JSON_PATH} "
        f"(size={len(json_text)/1024:.1f} KB, 24h_err={daily_sum_err:.2e}, wo_err={wo_sum_err:.2e})"
    )
    return payload


if __name__ == "__main__":
    run_analytics_and_export()
