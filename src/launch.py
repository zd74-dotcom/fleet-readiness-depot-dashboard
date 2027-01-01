"""Austin launch decision and paired 30-day capacity experiments on synthetic histories."""
from __future__ import annotations

from collections import defaultdict
from heapq import heapify, heappop, heappush
from itertools import product
from statistics import fmean

import numpy as np
import pandas as pd

from src.config import COMPOSITE_WEIGHTS, TARGETS
from src.simulate_fleet_data import _dispatch_result

GATES = {
    "readiness_rate_pct": ("Readiness", ">=", 88.0, "%"),
    "corrective_mttr_hrs": ("Corrective MTTR", "<=", 4.5, "h"),
    "ontime_dispatch_pct": ("On-time dispatch", ">=", 90.0, "%"),
}
# Monthly planning inputs in USD, not vendor quotes or realized savings.
COSTS = {"technician": 36000, "bay": 6000, "stock": 4500}
SEEDS = range(100, 130)
DAYS = 30
SIZES = (25, 35, 50)
BASE_BAYS = 2
BASE_TECHS = 2
STOCK_REDUCTION = 0.60
INTAKE_FLOOR = 0.25
HORIZON = DAYS * 86400
# Same order as COMPOSITE_WEIGHTS. Yellow earns 70 and the target earns 100.
TARGET_WEIGHTS = (0.25, 0.20, 0.15, 0.10, 0.10, 0.20)
YELLOW = (85, 5.5, 62, 4.8, 5.5, 88)


def target_score(row):
    total = 0.0
    for key, amber, weight in zip(COMPOSITE_WEIGHTS, YELLOW, TARGET_WEIGHTS, strict=True):
        points = 70 + 30 * (row[key] - amber) / (TARGETS[key] - amber)
        total += weight * max(0, min(points, 100))
    return round(total + 1e-9, 2)  # Excel rounds positive halfway scores up.


def checks(row):
    return [
        {"key": key, "label": label, "operator": op, "threshold": limit,
         "unit": unit, "value": row[key],
         "passes": bool(row[key] >= limit if op == ">=" else row[key] <= limit)}
        for key, (label, op, limit, unit) in GATES.items()
    ]


def _collect_histories(daily, orders, dispatch):
    """Sample entire vehicle histories so workload, shift and cause mix stay paired."""
    start = pd.Timestamp(daily.date.max()) - pd.Timedelta(days=DAYS - 1)
    def seconds(column):
        return (pd.to_datetime(column) - start).dt.total_seconds().fillna(0).astype(int)

    def recent(df, field):
        return df.loc[(df.depot_id == "AUS-01") &
                      (df[field] >= start.strftime("%Y-%m-%d"))].copy()

    jobs = recent(orders, "opened_date")
    jobs["arrival"] = seconds(jobs.opened_at)
    slots = recent(dispatch, "date")
    for key in ("scheduled_dispatch_at", "proposed_dispatch_at", "retest_until"):
        slots[key] = seconds(slots[key])
    histories = []
    for vehicle, days in recent(daily, "date").groupby("vehicle_id"):
        work = [(r.arrival, r.diagnostics_hrs, r.parts_wait_hrs,
                 r.active_repair_hrs + r.calibration_qa_hrs,
                 r.work_order_type == "Unscheduled Corrective")
                for r in jobs[jobs.vehicle_id == vehicle].itertuples()]
        shifts = [(r.scheduled_dispatch_at, r.proposed_dispatch_at, r.retest_until, r.cancelled)
                  for r in slots[slots.vehicle_id == vehicle].itertuples()]
        histories.append((work, shifts, days.charging_turnaround_hrs.sum()))
    return histories


def _capacity_replay(sample, technician, bay, stock):
    """Queue arrivals for a bay, then queue diagnosis and repair separately for staff.

    A vehicle retains the bay during a parts wait. A technician can work on another
    job during that wait. Queues are FIFO within each stage. Intervals are in seconds.
    """
    events, holds, repairs = [], defaultdict(list), []
    for vid, (jobs, _, _) in enumerate(sample):
        for idx, (arrival, diag, parts, repair, corrective) in enumerate(jobs):
            events.append((arrival + round(INTAKE_FLOOR * 3600), 0, vid, idx,
                           arrival, diag, parts, repair, corrective))
    heapify(events)
    bays = [0] * (BASE_BAYS + bay)
    staff = [0] * (BASE_TECHS + technician)
    # Event codes 0 = waiting to reserve a bay, 1 = diagnose, 2 = finish repair.
    # A bay reservation must remain pending until its release time becomes known.
    waiting = []
    last_clear = defaultdict(int)
    busy = set()
    while events:
        at, stage, vid, idx, opened, diag, parts, repair, corrective = heappop(events)
        fields = (vid, idx, opened, diag, parts, repair, corrective)
        if stage == 0:
            heappush(waiting, (at, *fields))
        elif stage == 1:
            done = max(at, heappop(staff)) + round(diag * 3600)
            heappush(staff, done)
            wait = round(parts * (1 - stock * STOCK_REDUCTION) * 3600)
            heappush(events, (done + wait, 2, *fields))
        elif stage == 2:
            done = max(at, heappop(staff)) + round(repair * 3600)
            heappush(staff, done)
            heappush(events, (done, 3, *fields))
        else:
            busy.remove(vid)
            heappush(bays, at)
            # Merge continuous holds on a vehicle for availability accounting.
            iv = holds[vid]
            if iv and opened <= iv[-1][1]:
                iv[-1] = (iv[-1][0], at)
            else:
                iv.append((opened, at))
            last_clear[vid] = at
            if corrective:
                repairs.append((at - opened) / 3600)
        deferred = []
        while waiting and bays:
            queued, *item = heappop(waiting)
            if item[0] in busy:
                deferred.append((queued, *item))
                continue
            begin = max(at, queued, heappop(bays), last_clear[item[0]])
            busy.add(item[0])
            heappush(events, (begin, 1, *item))
        for job in deferred:
            heappush(waiting, job)
    assert not waiting and not busy

    def service_clock(s):
        days, rem = divmod(s, 86400)
        return days * 18 + max(0, rem / 3600 - 6)

    unavailable = lost_service = 0.0
    ontime = missed = scheduled = 0
    for vid, (_, shifts, charge) in enumerate(sample):
        iv = holds[vid]
        down = sum((min(b, HORIZON) - a) / 3600 for a, b in iv)
        lost_service += sum(service_clock(min(b, HORIZON)) - service_clock(a) for a, b in iv)
        unavailable += min(DAYS * 24, down + charge)
        for shift, proposed, retest, cancelled in shifts:
            status = _dispatch_result(shift, proposed, iv, retest, cancelled)[1]
            ontime += status == "On-Time"
            missed += status == "Missed"
            scheduled += 1
    return {
        "readiness_rate_pct": float(100 * (1 - unavailable / (len(sample) * DAYS * 24))),
        "corrective_mttr_hrs": fmean(repairs),
        "p90_repair_hrs": float(np.quantile(repairs, 0.90)),
        "ontime_dispatch_pct": 100 * ontime / scheduled,
        "missed": missed, "scheduled": scheduled, "lost_hours": lost_service,
    }


def run_stress(histories, seeds=SEEDS):
    rows = []
    for size in SIZES:
        outcomes = defaultdict(list)
        for seed in seeds:
            ids = np.random.default_rng(seed).integers(0, len(histories), size=size)
            sample = [histories[i] for i in ids]
            for variant in product((0, 1), repeat=3):
                outcomes[variant].append(_capacity_replay(sample, *variant))
        base = outcomes[0, 0, 0]
        for variant, runs in outcomes.items():
            labels = [name for name, enabled in zip(COSTS, variant) if enabled]
            cost = sum(COSTS[k] for k in labels)
            recovered = fmean(a["lost_hours"] - b["lost_hours"] for a, b in zip(base, runs))
            passes = sum(all(g["passes"] for g in checks(r)) for r in runs)
            avg = {k: round(fmean(r[k] for r in runs), 3) for k in runs[0]}
            rows.append({
                "vehicles": size, "scenario": " + ".join(labels) or "current allocation",
                **avg, "monthly_usd": cost, "recovered_hours": round(recovered, 2),
                "usd_per_hour": round(cost / recovered, 2) if recovered > 0 else None,
                "passing_seeds": passes, "qualifies": passes >= 0.90 * len(seeds),
                "dispatch_p10": round(float(np.quantile([r["ontime_dispatch_pct"] for r in runs], .1)), 2),
                "dispatch_p90": round(float(np.quantile([r["ontime_dispatch_pct"] for r in runs], .9)), 2),
            })
    return rows


def launch_analysis(windows, daily, orders, dispatch):
    current = windows["last_30d"]["by_depot"]["AUS-01"]["kpis"]
    full = windows["full_180d"]["by_depot"]["AUS-01"]["kpis"]
    gates = checks(current)
    rows = run_stress(_collect_histories(daily, orders, dispatch))
    decisions = {}
    for size in SIZES:
        eligible = [r for r in rows if r["vehicles"] == size and r["qualifies"]]
        winner = min(eligible, key=lambda r: (r["monthly_usd"], r["scenario"]), default=None)
        decisions[str(size)] = winner["scenario"] if winner else None
    return {
        "gates": gates, "decision": "Review expansion" if all(g["passes"] for g in gates) else "Hold",
        "seed_count": len(SEEDS), "scenarios": rows, "least_cost": decisions,
        "peer_score": full["composite_score"], "fixed_score": full["target_score"],
        "costs": COSTS, "base_techs": BASE_TECHS, "base_bays": BASE_BAYS,
        "stock_reduction": STOCK_REDUCTION, "intake_hours": INTAKE_FLOOR,
    }
