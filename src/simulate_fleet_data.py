"""Deterministic simulated Autonomous Vehicle (AV) fleet operations data generator.

Generates 5 strictly reconciled CSV tables under data/raw/:
  1. depots.csv                 (6 depots)
  2. vehicles.csv               (200 AVs across Gen-3.1 & Gen-3.2 hardware)
  3. maintenance_work_orders.csv (~6,000-8,000 exact 5-stage work orders)
  4. vehicle_daily_status.csv   (36,000 rows: 200 AVs x 180 days, exact 24.0h sum)
  5. dispatch_logs.csv          (~55,000-65,000 shift-level dispatch assignments)

Key invariants:
  - Work order stages satisfy:
      total_tat_hrs == intake_queue_hrs + diagnostics_hrs + parts_wait_hrs
                       + active_repair_hrs + calibration_qa_hrs
  - Daily vehicle status downtime hours are computed strictly by merging each
    vehicle's work-order intervals and clipping to exact calendar-day bounds.
  - All 5 daily state buckets sum to exactly 24.000000 hours per vehicle-day.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from src.config import (
    DATA_RAW_DIR,
    DEPOTS,
    OPERATING_WINDOW_HRS,
    PM_SUBSYSTEM,
    RANDOM_SEED,
    SHIFTS,
    SIM_DAYS,
    SIM_START_DATE,
    SUBSYSTEMS,
    ensure_directories,
)


def _merge_intervals(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Merge potentially overlapping [start, end] hour intervals."""
    if not intervals:
        return []
    sorted_iv = sorted(intervals, key=lambda x: x[0])
    merged = [sorted_iv[0]]
    for start, end in sorted_iv[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _subtract_intervals(
    base: List[Tuple[float, float]], subtract: List[Tuple[float, float]]
) -> List[Tuple[float, float]]:
    """Return intervals in base that do not overlap any interval in subtract."""
    if not base or not subtract:
        return base
    sub_merged = _merge_intervals(subtract)
    result: List[Tuple[float, float]] = []
    for b_start, b_end in base:
        cur = b_start
        for s_start, s_end in sub_merged:
            if s_end <= cur:
                continue
            if s_start >= b_end:
                break
            if s_start > cur:
                result.append((cur, s_start))
            cur = max(cur, s_end)
            if cur >= b_end:
                break
        if cur < b_end:
            result.append((cur, b_end))
    return result


def _clip_hours_for_day(
    merged_intervals: List[Tuple[float, float]], day_start: float, day_end: float
) -> float:
    """Total overlap hours between merged intervals and [day_start, day_end]."""
    total = 0.0
    for start, end in merged_intervals:
        if end <= day_start:
            continue
        if start >= day_end:
            break
        total += min(end, day_end) - max(start, day_start)
    return total


def _gamma_draw(rng: np.random.Generator, mean: float, shape: float, floor: float = 0.05) -> float:
    """Draw a positive right-skewed duration from Gamma(shape, mean/shape)."""
    scale = max(mean / shape, 1e-4)
    return float(max(floor, rng.gamma(shape=shape, scale=scale)))


def _build_depots_df() -> pd.DataFrame:
    rows = []
    for d in DEPOTS:
        rows.append(
            {
                "depot_id": d["depot_id"],
                "depot_name": d["depot_name"],
                "market": d["market"],
                "city": d["city"],
                "vehicle_count": d["vehicle_count"],
                "maintenance_bays": d["maintenance_bays"],
                "dc_fast_chargers": d["dc_fast_chargers"],
                "tech_headcount": d["tech_headcount"],
                "archetype": d["archetype"],
                "odd_profile": d["odd_profile"],
            }
        )
    return pd.DataFrame(rows)


def _build_vehicles_df(rng: np.random.Generator, sim_start: datetime) -> pd.DataFrame:
    rows = []
    vid = 1
    for d in DEPOTS:
        n = d["vehicle_count"]
        n_gen32 = int(round(n * d["gen32_share"]))
        gens = ["Gen-3.2"] * n_gen32 + ["Gen-3.1"] * (n - n_gen32)
        rng.shuffle(gens)
        for i in range(n):
            gen = gens[i]
            # Gen-3.1 vehicles are older and carry higher cumulative mileage
            base_age_days = rng.integers(240, 520) if gen == "Gen-3.1" else rng.integers(45, 220)
            commissioned = sim_start - timedelta(days=int(base_age_days))
            odometer_km = round(float(base_age_days * rng.uniform(135, 190)), 1)
            reliability_factor = float(
                np.clip(rng.normal(1.06 if gen == "Gen-3.1" else 0.91, 0.14), 0.72, 1.38)
            )
            rows.append(
                {
                    "vehicle_id": f"AV-{vid:03d}",
                    "depot_id": d["depot_id"],
                    "hardware_gen": gen,
                    "commissioned_date": commissioned.strftime("%Y-%m-%d"),
                    "initial_odometer_km": odometer_km,
                    "battery_health_pct": round(
                        float(np.clip(rng.normal(93.8 if gen == "Gen-3.1" else 97.6, 1.7), 88.0, 99.8)),
                        2,
                    ),
                    "reliability_factor": round(reliability_factor, 4),
                }
            )
            vid += 1
    return pd.DataFrame(rows)


def _simulate_work_orders(
    rng: np.random.Generator, vehicles_df: pd.DataFrame, sim_start: datetime
) -> Tuple[pd.DataFrame, Dict[str, List[Tuple[float, float]]], Dict[str, List[Tuple[float, float]]]]:
    """Simulate work orders and return DF + per-vehicle raw interval lists."""
    depot_map = {d["depot_id"]: d for d in DEPOTS}
    sub_probs = np.array([s["share"] for s in SUBSYSTEMS], dtype=float)
    sub_probs = sub_probs / sub_probs.sum()

    wo_rows = []
    unsched_intervals: Dict[str, List[Tuple[float, float]]] = {}
    pm_intervals: Dict[str, List[Tuple[float, float]]] = {}
    wo_counter = 1

    total_horizon_hrs = SIM_DAYS * 24.0

    for v in vehicles_df.itertuples(index=False):
        depot = depot_map[v.depot_id]
        did = depot["depot_id"]
        vid = v.vehicle_id
        unsched_intervals[vid] = []
        pm_intervals[vid] = []

        # Track last occupied end time per vehicle to avoid chaotic self-overlap
        vehicle_busy_until = -1.0

        # 1. Scheduled Preventive Maintenance (PM) on staggered cadence
        pm_interval = depot["pm_interval_days"]
        first_pm_day = int(rng.integers(1, pm_interval + 1))
        pm_day = first_pm_day
        while pm_day < SIM_DAYS:
            # Schedule overnight PM window starting between 00:30 and 03:30
            start_hr = pm_day * 24.0 + float(rng.uniform(0.5, 3.5))
            intake = _gamma_draw(rng, PM_SUBSYSTEM["intake_hrs"] * depot["intake_scale"], shape=2.8, floor=0.10)
            diag = _gamma_draw(rng, PM_SUBSYSTEM["diag_hrs"] * depot["diag_scale"], shape=3.2, floor=0.12)
            has_parts = rng.random() < (depot["parts_wait_prob"] * PM_SUBSYSTEM["parts_mult"])
            parts = (
                _gamma_draw(rng, PM_SUBSYSTEM["parts_wait_hrs"] * depot["parts_wait_scale"] * 2.5, shape=1.7, floor=0.25)
                if has_parts
                else 0.0
            )
            repair = _gamma_draw(rng, PM_SUBSYSTEM["repair_hrs"] * depot["repair_scale"], shape=4.0, floor=0.45)
            calib = _gamma_draw(rng, PM_SUBSYSTEM["calib_hrs"] * depot["calib_scale"], shape=3.5, floor=0.20)

            # Exact 6-decimal rounding while guaranteeing exact conservation
            intake = round(intake, 6)
            diag = round(diag, 6)
            parts = round(parts, 6)
            repair = round(repair, 6)
            calib = round(calib, 6)
            total_tat = round(intake + diag + parts + repair + calib, 6)
            active_mttr = round(diag + repair + calib, 6)
            nva_wait = round(intake + parts, 6)

            end_hr = start_hr + total_tat
            if end_hr <= total_horizon_hrs:
                opened_at = sim_start + timedelta(hours=start_hr)
                cleared_at = sim_start + timedelta(hours=end_hr)
                wo_rows.append(
                    {
                        "work_order_id": f"WO-{wo_counter:06d}",
                        "vehicle_id": vid,
                        "depot_id": did,
                        "hardware_gen": v.hardware_gen,
                        "work_order_type": "Scheduled PM",
                        "subsystem": PM_SUBSYSTEM["name"],
                        "subsystem_code": PM_SUBSYSTEM["code"],
                        "severity": "Planned",
                        "opened_at": opened_at.strftime("%Y-%m-%d %H:%M:%S"),
                        "cleared_at": cleared_at.strftime("%Y-%m-%d %H:%M:%S"),
                        "opened_date": opened_at.strftime("%Y-%m-%d"),
                        "month_index": int(pm_day // 30) + 1,
                        "intake_queue_hrs": intake,
                        "diagnostics_hrs": diag,
                        "parts_wait_hrs": parts,
                        "active_repair_hrs": repair,
                        "calibration_qa_hrs": calib,
                        "active_mttr_hrs": active_mttr,
                        "nva_wait_hrs": nva_wait,
                        "total_tat_hrs": total_tat,
                        "parts_delayed": int(parts > 0.0),
                        "ota_wave_flag": 0,
                        "start_hr": start_hr,
                        "end_hr": end_hr,
                    }
                )
                pm_intervals[vid].append((start_hr, end_hr))
                wo_counter += 1

            pm_day += int(max(9, round(pm_interval + rng.normal(0, 1.5))))

        # 2. Unscheduled Corrective Maintenance Events (day-by-day Poisson arrivals)
        # Reset sequential busy tracker so corrective events check overlap against PM + prior corrective WOs properly
        vehicle_busy_until = -1.0
        for day_idx in range(SIM_DAYS):
            # Temporal dynamics:
            # - SFO-01 & SEA-01: Month 3-4 sensor/firmware wave resolved by OTA update in Month 5
            # - AUS-01: Ramp-up learning curve improving from Month 1 (1.28x) to Month 6 (0.78x)
            # - LAS-01 / LAS-02: Mild summer heat battery/thermal pressure in Months 1-2
            temp_fault_mult = 1.0
            temp_stage_mult = 1.0
            ota_wave = 0
            if did in ("SFO-01", "SEA-01") and 60 <= day_idx < 120:
                temp_fault_mult = 1.28 if did == "SEA-01" else 1.22
                temp_stage_mult = 1.12
                ota_wave = 1
            elif did in ("SFO-01", "SEA-01") and day_idx >= 120:
                temp_fault_mult = 0.88  # Post-OTA stabilization
                temp_stage_mult = 0.94
            elif did == "AUS-01":
                progress = day_idx / float(SIM_DAYS - 1)
                temp_fault_mult = 1.28 - 0.50 * progress
                temp_stage_mult = 1.24 - 0.42 * progress
            elif did in ("LAS-01", "LAS-02") and day_idx < 60:
                temp_fault_mult = 1.10

            # Base expected unscheduled faults per vehicle-day (~0.10-0.16)
            lam = 0.112 * depot["fault_rate_mult"] * v.reliability_factor * temp_fault_mult
            n_events = int(rng.poisson(lam))
            if n_events == 0:
                continue
            n_events = min(n_events, 2)  # Cap extreme single-day stacking

            for _ in range(n_events):
                # Most faults surface during active service hours (06:00 - 23:00)
                start_hr = day_idx * 24.0 + float(rng.uniform(5.5, 22.8))
                if start_hr < vehicle_busy_until + 1.0:
                    continue
                if any(pm_s - 0.5 <= start_hr <= pm_e + 0.5 for pm_s, pm_e in pm_intervals[vid]):
                    continue

                # During OTA wave at SFO/SEA, tilt toward Sensor & Compute
                if ota_wave == 1:
                    adj_probs = sub_probs.copy()
                    adj_probs[0] *= 1.45
                    adj_probs[1] *= 1.35
                    adj_probs = adj_probs / adj_probs.sum()
                    sub = SUBSYSTEMS[int(rng.choice(len(SUBSYSTEMS), p=adj_probs))]
                else:
                    sub = SUBSYSTEMS[int(rng.choice(len(SUBSYSTEMS), p=sub_probs))]

                severity = str(rng.choice(["Minor", "Major", "Critical"], p=sub["severity_probs"]))
                sev_mult = {"Minor": 0.68, "Major": 1.02, "Critical": 1.52}[severity]
                gen_mult = 1.08 if v.hardware_gen == "Gen-3.1" else 0.92

                # Slightly longer queue during evening/peak congestion or bay-constrained depots
                tod = start_hr % 24.0
                peak_queue_mult = 1.25 if (15.0 <= tod <= 21.0 or 6.0 <= tod <= 10.0) else 0.92

                intake = _gamma_draw(
                    rng,
                    sub["intake_hrs"] * depot["intake_scale"] * peak_queue_mult * temp_stage_mult,
                    shape=2.0,
                    floor=0.12,
                )
                diag = _gamma_draw(
                    rng,
                    sub["diag_hrs"] * depot["diag_scale"] * sev_mult * gen_mult * temp_stage_mult,
                    shape=2.5,
                    floor=0.15,
                )
                parts_prob = min(0.68, depot["parts_wait_prob"] * sub["parts_mult"] * (1.20 if severity == "Critical" else 1.0))
                has_parts = rng.random() < parts_prob
                parts = (
                    _gamma_draw(
                        rng,
                        sub["parts_wait_hrs"] * depot["parts_wait_scale"] * (1.25 if severity == "Critical" else 1.0),
                        shape=1.45,
                        floor=0.35,
                    )
                    if has_parts
                    else 0.0
                )
                repair = _gamma_draw(
                    rng,
                    sub["repair_hrs"] * depot["repair_scale"] * sev_mult * gen_mult * temp_stage_mult,
                    shape=2.8,
                    floor=0.22,
                )
                calib = _gamma_draw(
                    rng,
                    sub["calib_hrs"] * depot["calib_scale"] * (1.15 if ota_wave else 1.0),
                    shape=2.8,
                    floor=0.12,
                )

                intake = round(intake, 6)
                diag = round(diag, 6)
                parts = round(parts, 6)
                repair = round(repair, 6)
                calib = round(calib, 6)
                total_tat = round(intake + diag + parts + repair + calib, 6)
                active_mttr = round(diag + repair + calib, 6)
                nva_wait = round(intake + parts, 6)
                end_hr = start_hr + total_tat

                # Clip strictly to simulation horizon so no floating open tail inflates cross-table mismatch
                if end_hr > total_horizon_hrs:
                    continue
                if any(start_hr < pm_e and end_hr > pm_s for pm_s, pm_e in pm_intervals[vid]):
                    continue

                opened_at = sim_start + timedelta(hours=start_hr)
                cleared_at = sim_start + timedelta(hours=end_hr)
                wo_rows.append(
                    {
                        "work_order_id": f"WO-{wo_counter:06d}",
                        "vehicle_id": vid,
                        "depot_id": did,
                        "hardware_gen": v.hardware_gen,
                        "work_order_type": "Unscheduled Corrective",
                        "subsystem": sub["name"],
                        "subsystem_code": sub["code"],
                        "severity": severity,
                        "opened_at": opened_at.strftime("%Y-%m-%d %H:%M:%S"),
                        "cleared_at": cleared_at.strftime("%Y-%m-%d %H:%M:%S"),
                        "opened_date": opened_at.strftime("%Y-%m-%d"),
                        "month_index": int(day_idx // 30) + 1,
                        "intake_queue_hrs": intake,
                        "diagnostics_hrs": diag,
                        "parts_wait_hrs": parts,
                        "active_repair_hrs": repair,
                        "calibration_qa_hrs": calib,
                        "active_mttr_hrs": active_mttr,
                        "nva_wait_hrs": nva_wait,
                        "total_tat_hrs": total_tat,
                        "parts_delayed": int(parts > 0.0),
                        "ota_wave_flag": ota_wave,
                        "start_hr": start_hr,
                        "end_hr": end_hr,
                    }
                )
                unsched_intervals[vid].append((start_hr, end_hr))
                wo_counter += 1
                vehicle_busy_until = max(vehicle_busy_until, end_hr)

    wo_df = pd.DataFrame(wo_rows).sort_values(["opened_at", "work_order_id"]).reset_index(drop=True)
    # Reassign sequential IDs after sorting chronologically
    wo_df["work_order_id"] = [f"WO-{i+1:06d}" for i in range(len(wo_df))]
    return wo_df, unsched_intervals, pm_intervals


def _build_daily_status_df(
    rng: np.random.Generator,
    vehicles_df: pd.DataFrame,
    unsched_intervals: Dict[str, List[Tuple[float, float]]],
    pm_intervals: Dict[str, List[Tuple[float, float]]],
    sim_start: datetime,
) -> pd.DataFrame:
    """Build exact 24.0-hour conserved daily vehicle status table."""
    depot_map = {d["depot_id"]: d for d in DEPOTS}
    rows = []

    dates = [sim_start + timedelta(days=i) for i in range(SIM_DAYS)]
    date_strs = [dt.strftime("%Y-%m-%d") for dt in dates]
    is_weekends = [1 if dt.weekday() >= 5 else 0 for dt in dates]
    week_starts = [(dt - timedelta(days=dt.weekday())).strftime("%Y-%m-%d") for dt in dates]

    for v in vehicles_df.itertuples(index=False):
        depot = depot_map[v.depot_id]
        vid = v.vehicle_id
        did = v.depot_id

        # Merge unscheduled first; subtract from PM so no hour is ever double-counted
        u_merged = _merge_intervals(unsched_intervals[vid])
        p_merged = _merge_intervals(_subtract_intervals(_merge_intervals(pm_intervals[vid]), u_merged))

        for day_idx in range(SIM_DAYS):
            d_start = day_idx * 24.0
            d_end = d_start + 24.0

            u_hrs = round(_clip_hours_for_day(u_merged, d_start, d_end), 6)
            p_hrs = round(_clip_hours_for_day(p_merged, d_start, d_end), 6)
            # Defensive cap against floating edge overshoot
            if u_hrs + p_hrs > 24.0:
                p_hrs = round(max(0.0, 24.0 - u_hrs), 6)

            available_hrs = max(0.0, 24.0 - u_hrs - p_hrs)
            is_wknd = is_weekends[day_idx]

            # Allocation of non-maintenance time into charging, active service, and idle-ready
            # Charging scales smoothly with availability
            avail_frac = available_hrs / 24.0
            charge_target = depot["charging_hrs_mean"] * (0.25 + 0.75 * avail_frac) * rng.uniform(0.84, 1.16)
            charging_hrs = round(float(np.clip(charge_target, 0.0, available_hrs * 0.45)), 6)

            post_charge_hrs = max(0.0, available_hrs - charging_hrs)

            # Operating window utilization target (adjusted by weekend pattern + AUS ramp-up)
            wknd_mult = depot["weekend_demand_mult"] if is_wknd else 1.0
            ramp_mult = 1.0
            if did == "AUS-01":
                ramp_mult = 0.88 + 0.22 * (day_idx / float(SIM_DAYS - 1))
            elif did in ("SFO-01", "SEA-01") and day_idx >= 120:
                ramp_mult = 1.04  # Post-OTA confidence lift

            op_window_avail = min(post_charge_hrs, OPERATING_WINDOW_HRS * (available_hrs / 24.0))
            active_target = (
                op_window_avail
                * depot["active_service_target"]
                * wknd_mult
                * ramp_mult
                * rng.normal(1.0, 0.065)
            )
            active_hrs = round(float(np.clip(active_target, 0.0, post_charge_hrs)), 6)
            idle_ready_hrs = round(max(0.0, 24.0 - u_hrs - p_hrs - charging_hrs - active_hrs), 6)

            # Adjust active_hrs for any 1e-6 rounding drift so sum == 24.000000 exactly
            drift = round(24.0 - (u_hrs + p_hrs + charging_hrs + active_hrs + idle_ready_hrs), 6)
            if drift != 0.0:
                if idle_ready_hrs + drift >= 0.0:
                    idle_ready_hrs = round(idle_ready_hrs + drift, 6)
                else:
                    active_hrs = round(max(0.0, active_hrs + drift), 6)

            # Pre-shift readiness gate check at 06:00 local time
            shift_gate_hr = d_start + 6.0
            in_u_at_gate = _clip_hours_for_day(u_merged, shift_gate_hr, shift_gate_hr + 0.25) > 0.0
            in_p_at_gate = _clip_hours_for_day(p_merged, shift_gate_hr, shift_gate_hr + 0.25) > 0.0
            if in_u_at_gate or in_p_at_gate:
                pre_shift_ready = 0
            else:
                # Small chance of failing automated pre-trip sensor/battery check even when out of shop
                fail_prob = depot["base_delay_prob"] * (0.48 if did == "FCS-01" else 0.58)
                if did in ("SFO-01", "SEA-01") and 60 <= day_idx < 120:
                    fail_prob *= 1.35
                pre_shift_ready = 0 if rng.random() < fail_prob else 1

            # Vehicle mileage proportional to active autonomous service hours (~24-31 km/h avg urban/arterial)
            km_per_hr = 29.5 if "LAS" in did else (26.5 if did == "FCS-01" else (21.5 if did == "SFO-01" else 23.5))
            revenue_km = round(float(active_hrs * km_per_hr * rng.uniform(0.90, 1.10)), 2)

            rows.append(
                {
                    "date": date_strs[day_idx],
                    "week_start": week_starts[day_idx],
                    "month_index": int(day_idx // 30) + 1,
                    "day_of_week": dates[day_idx].strftime("%a"),
                    "is_weekend": is_wknd,
                    "vehicle_id": vid,
                    "depot_id": did,
                    "hardware_gen": v.hardware_gen,
                    "active_service_hrs": active_hrs,
                    "idle_ready_hrs": idle_ready_hrs,
                    "charging_turnaround_hrs": charging_hrs,
                    "scheduled_pm_hrs": p_hrs,
                    "unscheduled_downtime_hrs": u_hrs,
                    "pre_shift_ready": pre_shift_ready,
                    "revenue_km": revenue_km,
                }
            )

    return pd.DataFrame(rows)


def _release_time(candidate: int, intervals: list[tuple[int, int]]) -> int:
    """Advance through sorted, half-open maintenance holds at CSV second precision."""
    for start, end in intervals:
        if candidate < start:
            break
        if candidate < end:
            candidate = end
    return candidate


def _dispatch_result(scheduled, proposed, intervals, retest_until=0, cancelled=False):
    """Keep the planned vehicle. A cancelled or >30 minute slot has no departure."""
    candidate = max(proposed, retest_until)
    cleared = _release_time(candidate, intervals)
    cause = None
    if cleared > candidate:
        cause = "Late Return from Maintenance"
    elif candidate > proposed:
        cause = "Pre-Trip Sensor Calibration Fail"
    if cancelled or cleared - scheduled > 1800:
        return None, "Missed", None if cancelled else cause
    if cleared - scheduled <= 300:
        return cleared, "On-Time", None
    return cleared, "Late", cause


def _build_dispatch_logs_df(
    rng: np.random.Generator,
    vehicles_df: pd.DataFrame,
    unsched_intervals: Dict[str, List[Tuple[float, float]]],
    pm_intervals: Dict[str, List[Tuple[float, float]]],
    daily_df: pd.DataFrame,
    sim_start: datetime,
) -> pd.DataFrame:
    """Build shift-level dispatch log correlated with maintenance clearance & depot saturation."""
    depot_map = {d["depot_id"]: d for d in DEPOTS}
    # Use the same truncation as opened_at and cleared_at in the exported work orders.
    def seconds(hours):
        return int(round(hours * 3600, 6))

    def stamp(offset):
        return (sim_start + timedelta(seconds=offset)).strftime("%Y-%m-%d %H:%M:%S")

    all_maint = {
        vid: [(seconds(a), seconds(b)) for a, b in
              _merge_intervals(unsched_intervals[vid] + pm_intervals[vid])]
        for vid in vehicles_df["vehicle_id"]
    }
    failed_gates = set(daily_df.loc[daily_df.pre_shift_ready == 0,
                                    ["vehicle_id", "date"]].itertuples(index=False, name=None))

    rows = []
    dispatch_counter = 1
    dates = [sim_start + timedelta(days=i) for i in range(SIM_DAYS)]
    date_strs = [dt.strftime("%Y-%m-%d") for dt in dates]
    week_starts = [(dt - timedelta(days=dt.weekday())).strftime("%Y-%m-%d") for dt in dates]

    # Pre-assign root-cause weights per depot archetype
    cause_weights = {
        "FCS-01": np.array([0.28, 0.24, 0.16, 0.16, 0.16]),
        "LAS-01": np.array([0.16, 0.36, 0.14, 0.22, 0.12]),
        "SFO-01": np.array([0.34, 0.18, 0.16, 0.16, 0.16]),
        "SEA-01": np.array([0.40, 0.16, 0.15, 0.15, 0.14]),
        "LAS-02": np.array([0.15, 0.26, 0.32, 0.19, 0.08]),
        "AUS-01": np.array([0.25, 0.22, 0.25, 0.16, 0.12]),
    }
    cause_names = [
        "Pre-Trip Sensor Calibration Fail",
        "Charging Queue Delay",
        "Late Return from Maintenance",
        "Bay/Staging Congestion",
        "Software OTA Hold",
    ]

    for v in vehicles_df.itertuples(index=False):
        depot = depot_map[v.depot_id]
        did = v.depot_id
        vid = v.vehicle_id
        m_iv = all_maint[vid]
        weights = cause_weights[did].copy()
        # Maintenance is attributed from the actual release check, never a random draw.
        weights[2] = 0

        for day_idx in range(SIM_DAYS):
            is_wknd = 1 if dates[day_idx].weekday() >= 5 else 0
            wknd_mult = depot["weekend_demand_mult"] if is_wknd else 1.0
            ramp_mult = 1.0
            if did == "AUS-01":
                progress = day_idx / float(SIM_DAYS - 1)
                ramp_mult = 1.25 - 0.42 * progress
            elif did in ("SFO-01", "SEA-01") and 60 <= day_idx < 120:
                ramp_mult = 1.18
            elif did in ("SFO-01", "SEA-01") and day_idx >= 120:
                ramp_mult = 0.88

            for shift in SHIFTS:
                # Assign roughly ~3.2 scheduled dispatches per available vehicle-day (~80% per shift prob)
                prob = min(0.95, shift["dispatch_prob"] * (0.94 + 0.08 * wknd_mult))
                if rng.random() > prob:
                    continue

                sched_offset = float(shift["start_hour"] + rng.uniform(0.0, 0.75))
                sched_hr = day_idx * 24.0 + sched_offset

                # Schedule first, without consulting future maintenance or dropping busy AVs.
                scheduled = seconds(sched_hr)
                delay_prob = depot["base_delay_prob"] * shift["demand_mult"] * ramp_mult
                if shift["start_hour"] == 15 and did in ("LAS-01", "LAS-02"):
                    delay_prob *= 1.18
                delayed = rng.random() < delay_prob
                cancelled = False
                cause = "None"
                if delayed:
                    w = weights.copy()
                    if shift["start_hour"] == 15:
                        w[1] *= 1.35
                    elif shift["start_hour"] == 6:
                        w[0] *= 1.35
                    if did in ("SFO-01", "SEA-01") and 60 <= day_idx < 120:
                        w[0] *= 1.40
                        w[4] *= 1.35
                    cause = str(rng.choice(cause_names, p=w / w.sum()))
                    cancelled = rng.random() < 0.10
                    offset_sec = round((rng.gamma(2.2, 6.2) + 5.2) * 60)
                else:
                    offset_sec = round(float(np.clip(rng.normal(1.1, 1.4), -2.0, 5.0)) * 60)
                proposed = scheduled + offset_sec
                # A failed 06:00–06:15 gate requires a simulated recheck at 06:30.
                failed = (vid, date_strs[day_idx]) in failed_gates and shift["start_hour"] == 6
                retest = day_idx * 86400 + 23400 if failed else 0
                actual, status, hold_cause = _dispatch_result(
                    scheduled, proposed, m_iv, retest, cancelled)
                release = _release_time(max(proposed, retest), m_iv)
                delay_mins = round((actual - scheduled) / 60, 4) if actual is not None else None
                recent = any(scheduled - 10800 <= end <= scheduled for _, end in m_iv)
                rows.append(
                    {
                        "dispatch_id": f"DSP-{dispatch_counter:06d}",
                        "date": date_strs[day_idx],
                        "week_start": week_starts[day_idx],
                        "month_index": int(day_idx // 30) + 1,
                        "vehicle_id": vid,
                        "depot_id": did,
                        "hardware_gen": v.hardware_gen,
                        "shift_name": shift["shift_name"],
                        "scheduled_dispatch_at": stamp(scheduled),
                        "proposed_dispatch_at": stamp(proposed),
                        "retest_until": stamp(retest) if failed else "",
                        "maintenance_hold": int(release > max(proposed, retest)),
                        "available_at": stamp(release),
                        "cancelled": int(cancelled),
                        "actual_dispatch_at": stamp(actual) if actual is not None else "",
                        "dispatch_delay_mins": delay_mins,
                        "status": status,
                        "delay_root_cause": hold_cause or cause,
                        "post_maint_dispatch": int(recent),
                    }
                )
                dispatch_counter += 1

    return pd.DataFrame(rows)


def generate_all_simulated_data(seed: int = RANDOM_SEED) -> Dict[str, pd.DataFrame]:
    """Generate and save all 5 simulated AV fleet CSV files."""
    ensure_directories()
    rng = np.random.default_rng(seed)
    sim_start = datetime.strptime(SIM_START_DATE, "%Y-%m-%d")

    depots_df = _build_depots_df()
    vehicles_df = _build_vehicles_df(rng, sim_start)
    wo_df, unsched_intervals, pm_intervals = _simulate_work_orders(rng, vehicles_df, sim_start)
    daily_df = _build_daily_status_df(rng, vehicles_df, unsched_intervals, pm_intervals, sim_start)
    dispatch_df = _build_dispatch_logs_df(rng, vehicles_df, unsched_intervals, pm_intervals, daily_df, sim_start)

    # Drop internal helper numeric columns before exporting work orders
    wo_export = wo_df.drop(columns=["start_hr", "end_hr"])

    depots_df.to_csv(DATA_RAW_DIR / "depots.csv", index=False)
    vehicles_df.to_csv(DATA_RAW_DIR / "vehicles.csv", index=False)
    wo_export.to_csv(DATA_RAW_DIR / "maintenance_work_orders.csv", index=False)
    daily_df.to_csv(DATA_RAW_DIR / "vehicle_daily_status.csv", index=False)
    dispatch_df.to_csv(DATA_RAW_DIR / "dispatch_logs.csv", index=False)

    print(
        f"[simulate] Wrote CSVs to {DATA_RAW_DIR}: "
        f"depots={len(depots_df)}, vehicles={len(vehicles_df)}, "
        f"work_orders={len(wo_export)}, daily_status={len(daily_df)}, "
        f"dispatch_logs={len(dispatch_df)}"
    )
    return {
        "depots": depots_df,
        "vehicles": vehicles_df,
        "work_orders": wo_export,
        "daily_status": daily_df,
        "dispatch_logs": dispatch_df,
    }


if __name__ == "__main__":
    generate_all_simulated_data()
