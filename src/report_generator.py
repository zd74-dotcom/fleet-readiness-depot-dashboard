"""Write the same launch evidence to the project introduction and decision report."""
from __future__ import annotations

from statistics import fmean

from src.config import REPORT_MD_PATH, ROOT_DIR
from src.launch import SEEDS


def _limits(series):
    mean = fmean(series)
    mr = fmean(abs(b - a) for a, b in zip(series, series[1:]))
    low, high = max(0, mean - 2.66 * mr), mean + 2.66 * mr
    return mean, low, high, sum(v < low or v > high for v in series)


def _write_intro(intro):
    path = ROOT_DIR / "README.md"
    start, end = "<!-- results:start -->", "<!-- results:end -->"
    before, current = path.read_text(encoding="utf-8").split(start)
    _, after = current.split(end)
    path.write_text(before + start + "\n" + intro + "\n" + end + after, encoding="utf-8")


def generate_executive_report(payload: dict) -> None:
    meta, audit, launch = payload["meta"], payload["release_audit"], payload["launch"]
    month = payload["windows"]["last_30d"]
    austin = month["by_depot"]["AUS-01"]
    kpis = austin["kpis"]
    full = payload["windows"]["full_180d"]
    net = full["network"]["kpis"]
    weeks = payload["weekly_trends"]["ALL"]
    trials = launch["scenarios"]
    largest = [r for r in trials if r["vehicles"] == 50]
    best = max(largest, key=lambda r: r["ontime_dispatch_pct"])
    efficient = min((r for r in largest if r["usd_per_hour"] is not None),
                    key=lambda r: r["usd_per_hour"], default=None)
    head = "Hold Austin at 25 vehicles" if launch["decision"] == "Hold" else "Review the next expansion step"
    passed = sum(g["passes"] for g in launch["gates"])
    intro = (f"**{head}.** I modeled {meta['vehicle_count']} vehicles across {meta['depot_count']} simulated depots. "
             f"Austin met {passed} of 3 launch criteria over the last 30 days. "
             f"Readiness was **{kpis['readiness_rate_pct']:.2f}%** against an 88% minimum, "
             f"mean corrective repair time was **{kpis['corrective_mttr_hrs']:.3f} hours** against a 4.5-hour maximum "
             f"and on-time dispatch was **{kpis['ontime_dispatch_pct']:.2f}%** against a 90% minimum.")
    _write_intro(intro)
    lines = [
        "# Austin expansion decision", "", intro, "",
        f"**Analysis period** · {month['date_min']} to {month['date_max']} · "
        f"{kpis['corrective_work_orders']:,} corrective jobs · {kpis['total_dispatches']:,} assigned shifts",
        "", "| Launch criterion | Austin | Threshold | Result |", "|---|---:|---:|---|",
    ]
    for g in launch["gates"]:
        lines.append(f"| {g['label']} | {g['value']}{g['unit']} | {g['operator']} {g['threshold']}{g['unit']} "
                     f"| {'Meets' if g['passes'] else 'Misses'} |")
    lines += [
        "", "Readiness measures the fraction of 24-hour vehicle time available for service. Repair time includes queueing through clearance on corrective jobs opened in the window. Dispatch includes missed shifts in the denominator. The network team uses a 94% on-time target. Austin’s launch review uses 90%.",
        "", "## Where to intervene", "",
        "First, reconcile pre-shift checks and late releases. Then run a limited parts pilot, with the original release rules intact. The leading recorded reasons for Austin’s late or missed shifts are shown below. These reasons come from simulation rules. A live investigation would need timestamps and independent review.",
        "", "| Recorded reason | Late | Missed | Share of exceptions |", "|---|---:|---:|---:|",
    ]
    for r in austin["root_causes"]:
        lines.append(f"| {r['cause']} | {r['late_count']} | {r['missed_count']} | {r['share_pct']:.1f}% |")
    lines += [
        "", "## Capacity experiment", "",
        f"At 50 vehicles, **{best['scenario']}** gives the highest mean on-time dispatch at "
        f"**{best['ontime_dispatch_pct']:.2f}%**. Its 10th to 90th percentile range across runs is "
        f"{best['dispatch_p10']:.2f}% to {best['dispatch_p90']:.2f}%.",
    ]
    if efficient:
        lines += ["", f"At this size, **{efficient['scenario']}** has the lowest estimated cost per recovered service hour, "
                  f"**${efficient['usd_per_hour']:.2f}**. It costs ${efficient['monthly_usd']:,} per month for "
                  f"{efficient['recovered_hours']:,.1f} hours of additional availability. A ±25% change in that input price "
                  f"moves the estimate to ${efficient['usd_per_hour']*.75:.2f}–${efficient['usd_per_hour']*1.25:.2f} with demand fixed."]
    lines += [
        "", f"To qualify, an option must meet all three thresholds together in at least 90% of the {len(SEEDS)} replays. "
        "Select the lowest incremental monthly cost among qualifying options. A dash means no positive recovery.",
        "", "| Vehicles | Lowest-cost qualifying option |", "|---:|---|",
    ]
    for size, choice in launch["least_cost"].items():
        lines.append(f"| {size} | {choice or 'None qualifies'} |")
    lines += [
        "", "### Mean outcomes across runs", "",
        "| AVs | Additional resources | Ready | MTTR h | P90 h | On time | Missed | $/mo | Hours back | $/hour | Passes |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in trials:
        rate = f"{r['usd_per_hour']:.2f}" if r["usd_per_hour"] is not None else "—"
        lines.append(f"| {r['vehicles']} | {r['scenario']} | {r['readiness_rate_pct']:.2f}% | "
                     f"{r['corrective_mttr_hrs']:.2f} | {r['p90_repair_hrs']:.2f} | {r['ontime_dispatch_pct']:.2f}% | "
                     f"{r['missed']:.1f} | {r['monthly_usd']:,} | {r['recovered_hours']:,.1f} | {rate} | "
                     f"{r['passing_seeds']}/{len(SEEDS)} |")
    costs = launch["costs"]
    lines += [
        "", "### How to read the experiment", "",
        f"1. Sample whole Austin vehicle histories with replacement from the last 30 days, using seeds {min(SEEDS)}–{max(SEEDS)}. Every option at a given fleet size sees the same jobs, cancellations, charges and shifts for each seed. Demand grows in proportion to vehicles. Repeated vehicle histories preserve daily timing and can accentuate peaks.",
        f"2. Replace recorded intake with {launch['intake_hours']*60:.0f} minutes plus a queue for {launch['base_bays']} dedicated bays and {launch['base_techs']} concurrent technicians. These are assumed allocations within the site's total staff and bays. Jobs hold a bay during parts waits and release the technician. One technician alone cannot expand capacity when every bay is occupied.",
        f"3. Test an extra staffed position across shifts (${costs['technician']:,}/month), an extra bay (${costs['bay']:,}) and parts stocking (${costs['stock']:,} for {launch['stock_reduction']:.0%} shorter parts waits). These are illustrative monthly amounts. They exclude build-out, charging expansion, training and revenue.",
        "4. Compare each option with the same-size replay using current allocation. Count reductions in unioned maintenance time during 06:00–24:00. Divide monthly cost by mean hours recovered. These are potential service hours. No passenger demand or revenue is inferred. P90 is the mean of within-run corrective repair percentiles.",
        "5. Start the replay with empty queues. Count downtime within the 30-day period and follow jobs to clearance for repair time. The replay uses the original pre-shift recheck times and charging totals. Its baseline can differ from the original telemetry. Missing carry-in work and frozen non-maintenance delays limit extrapolation.",
        "", "## Release reconciliation", "",
        f"Snapshot `{meta['snapshot']}` · Seed {meta['seed']} · {meta['date_min']} to {meta['date_max']} · "
        f"{meta['daily_status_rows']:,} vehicle-days · {meta['work_order_count']:,} work orders.",
        "",
        f"Of **{meta['dispatch_log_count']:,}** scheduled shifts, **{audit['departures']:,}** departed and **{audit['missed']:,}** were missed. "
        f"Maintenance held {audit['held']:,} non-cancelled proposals, of which {audit['held_missed']:,} missed the release window. "
        f"The [SQL audit](../sql/release_audit.sql) found **{audit['conflicts']}** departures in open work orders and **{audit['bad_status']}** inconsistent statuses.",
        "", "Scheduled vehicle and time are immutable. The model waits through the last blocking interval, including an assumed 06:30 retest after a failed morning check. A release exactly at clearance is permitted. A cancellation or delay beyond 30 minutes leaves the departure and observed delay empty. No replacement vehicle is assumed. Shift timing and daily service hours are separate models.",
        "", "## Six-depot comparison", "",
        "| Depot | Ready | MTTR | On time | Peer score | Fixed score |", "|---|---:|---:|---:|---:|",
    ]
    for r in full["depot_scorecard"]:
        lines.append(f"| {r['depot_id']} | {r['readiness_rate_pct']:.2f}% | {r['corrective_mttr_hrs']:.3f} h | "
                     f"{r['ontime_dispatch_pct']:.2f}% | {r['composite_score']:.1f} | {r['target_score']:.2f} |")
    lines += [
        "", "Readiness, MTTR, utilization, turnaround, downtime and on-time dispatch enter the peer score with weights of 25/18/15/12/12/18 percent. Min–max scaling makes a zero possible even when a depot has meaningful capacity. The workbook uses fixed targets with 25/20/15/10/10/20 percent weights. It awards 70 at the watch level and 100 at target, with linear interpolation clipped to 0–100. Neither composite decides a launch.",
        "", "## Weekly network control limits", "",
        "The individuals chart uses the weekly mean ± 2.66 times the mean absolute successive change. A signal here means a point outside the limits. The final week can be partial. These descriptive limits are separate from business targets.",
        "", "| Metric | Center | Lower | Upper | Signals |", "|---|---:|---:|---:|---:|",
    ]
    for key, label in [("readiness_pct", "Readiness (%)"), ("corrective_mttr_hrs", "Corrective MTTR (h)")]:
        mean, low, high, signals = _limits(weeks[key])
        lines.append(f"| {label} | {mean:.3f} | {low:.3f} | {high:.3f} | {signals} |")
    scenario = payload["simulator"]["scenarios_network"]["base"]
    lines += [
        "", "## Separate network what-if model", "",
        f"The full network starts at {net['readiness_rate_pct']:.2f}% readiness, {net['corrective_mttr_hrs']:.3f} h corrective MTTR and {net['ontime_dispatch_pct']:.2f}% on time. Cutting intake and parts waits by 40%, diagnosis and calibration by 30%, fault frequency by 15% and staging failures by 38% yields {scenario['readiness_new_pct']:.2f}%, {scenario['mttr_new_hrs']:.3f} h and {scenario['ontime_new_pct']:.2f}% respectively. The model applies a 0.90 response factor to reductions in corrective downtime, capped at 65% of maintenance-related failures. These assumptions require validation.",
        "", "The [network model](../src/simulator_model.py) operates on aggregate hours and failures. Do not add its estimates to the Austin queue replay. Any annualized hours assume constant demand and operating conditions. The California comparison is separate from these simulated results.",
        "", "## Decision owner and follow-up", "",
        "The depot manager reviews the [launch checklist](../playbooks/03_domicile_launch_fmea_aus01.md) after a 30-day pilot. Use a matched comparison of work type and shift. Review missed assignments, parts spending and repeat work weekly. Stop on any release conflict. Keep the fleet at its current size if a threshold fails or sign-off is missing.",
        "", "[Dashboard preview](figures/dashboard.png) · [Weekly trends](figures/01_fleet_readiness_utilization_trends.png) · [Dispatch causes](figures/05_ontime_dispatch_root_causes.png) · [Scenario comparison](figures/06_optimization_scenarios_impact.png)",
    ]
    REPORT_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
