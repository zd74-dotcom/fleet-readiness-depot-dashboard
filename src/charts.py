"""Generate 7 publication-quality static PNG charts (200 DPI) for reports/figures/."""

from __future__ import annotations

import os

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FIGURES_DIR, ensure_directories

# Consistent executive palette matching the interactive dashboard
COLORS = {
    "navy": "#0f172a",
    "slate": "#475569",
    "muted": "#94a3b8",
    "grid": "#e2e8f0",
    "bg": "#ffffff",
    "teal": "#0f766e",
    "teal_light": "#14b8a6",
    "blue": "#2563eb",
    "amber": "#d97706",
    "red": "#dc2626",
    "purple": "#7c3aed",
    "emerald": "#059669",
    "sky": "#0284c7",
}

DEPOT_COLORS = {
    "FCS-01": "#0f766e",
    "LAS-01": "#2563eb",
    "SFO-01": "#7c3aed",
    "SEA-01": "#0284c7",
    "LAS-02": "#d97706",
    "AUS-01": "#dc2626",
}


def _apply_base_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "#ffffff",
            "axes.facecolor": "#ffffff",
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.8,
            "axes.titleweight": "bold",
            "axes.titlesize": 11.5,
            "axes.titlecolor": "#0f172a",
            "axes.labelsize": 9.5,
            "axes.labelcolor": "#334155",
            "xtick.color": "#475569",
            "ytick.color": "#475569",
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "font.family": "DejaVu Sans",
            "grid.color": "#e2e8f0",
            "grid.linewidth": 0.7,
            "legend.frameon": True,
            "legend.facecolor": "#ffffff",
            "legend.edgecolor": "#e2e8f0",
            "legend.fontsize": 8.2,
        }
    )


def _chart_01_readiness_utilization_trends(payload: dict) -> None:
    wt = payload["weekly_trends"]["ALL"]
    targets = payload["targets"]
    weeks = pd.to_datetime(wt["weeks"])

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.5, 7.6), sharex=True, gridspec_kw={"height_ratios": [1.15, 1.0]})

    # Top panel: Readiness & Utilization % with target lines
    ax1.plot(weeks, wt["readiness_pct"], color=COLORS["teal"], linewidth=2.4, marker="o", markersize=4, label="Vehicle Readiness Rate %")
    ax1.plot(weeks, wt["utilization_pct"], color=COLORS["blue"], linewidth=2.2, marker="s", markersize=3.8, label="Fleet Utilization % (18h Window)")
    ax1.axhline(targets["readiness_rate_pct"], color=COLORS["teal"], linestyle="--", linewidth=1.1, alpha=0.65, label=f"Readiness Target ({targets['readiness_rate_pct']:.0f}%)")
    ax1.axhline(targets["fleet_utilization_pct"], color=COLORS["blue"], linestyle=":", linewidth=1.2, alpha=0.75, label=f"Utilization Target ({targets['fleet_utilization_pct']:.0f}%)")

    # Highlight Month 3-4 OTA sensor wave (Aug-Sep)
    wave_start = pd.Timestamp("2026-07-31")
    wave_end = pd.Timestamp("2026-09-29")
    ax1.axvspan(wave_start, wave_end, color="#fef3c7", alpha=0.55, zorder=0)
    ax1.text(
        wave_start + (wave_end - wave_start) / 2,
        94.0,
        "SFO/SEA Sensor\nFault Wave",
        ha="center",
        va="top",
        fontsize=8,
        color="#92400e",
        fontweight="bold",
    )
    ax1.axvline(wave_end, color=COLORS["emerald"], linestyle="-.", linewidth=1.1, alpha=0.75)
    ax1.text(wave_end + pd.Timedelta(days=2), 93.6, "OTA Fix", fontsize=8, color=COLORS["emerald"], fontweight="bold", va="top")

    ax1.set_ylim(54, 96)
    ax1.set_ylabel("Percentage (%)")
    ax1.set_title("Weekly Fleet Readiness & Utilization vs. SLA Targets (200 AVs, 6 Depots)", loc="left", pad=10)
    ax1.grid(axis="y", alpha=0.8)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="lower right", ncol=2)

    # Bottom panel: 24-hour fleet state composition
    ax2.stackplot(
        weeks,
        wt["active_hrs_day"],
        wt["idle_ready_hrs_day"],
        wt["charging_hrs_day"],
        wt["pm_hrs_day"],
        wt["unsched_dt_hrs_day"],
        labels=[
            "Active Service",
            "Idle-Ready (Standby)",
            "Charging Turnaround",
            "Scheduled PM",
            "Unscheduled Downtime",
        ],
        colors=[COLORS["teal"], "#5eead4", COLORS["sky"], COLORS["amber"], COLORS["red"]],
        alpha=0.90,
    )
    ax2.set_ylim(0, 24.5)
    ax2.set_ylabel("Hours / Vehicle-Day (Exact 24.0h)")
    ax2.set_title("24-Hour Fleet State Allocation (Conserved Vehicle-Hours)", loc="left", pad=8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=5)
    ax2.xaxis.set_major_locator(mdates.WeekdayLocator(interval=3))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))

    fig.suptitle("Fleet Readiness & Utilization Time-Series vs. SLA Targets", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.04, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0.04, 1, 0.95])
    fig.savefig(FIGURES_DIR / "01_fleet_readiness_utilization_trends.png", dpi=200)
    plt.close(fig)


def _chart_02_depot_scorecard(payload: dict) -> None:
    depots = payload["windows"]["full_180d"]["depot_scorecard"]
    labels = [f"{d['depot_id']}\n({d['city'].split(',')[0]})" for d in depots]
    metrics = [
        ("Readiness %", "readiness_rate_pct", "{:.1f}%"),
        ("MTTR (h)", "corrective_mttr_hrs", "{:.2f}"),
        ("Util. %", "fleet_utilization_pct", "{:.1f}%"),
        ("TAT (h)", "maint_tat_hrs", "{:.2f}"),
        ("Downtime %", "downtime_pct", "{:.1f}%"),
        ("On-Time %", "ontime_dispatch_pct", "{:.1f}%"),
    ]
    norm_keys = ["Readiness", "MTTR", "Utilization", "TAT", "Low Downtime", "On-Time Dispatch"]

    z_mat = np.array([[d["norm_scores"][nk] for nk in norm_keys] for d in depots])

    fig, (ax_hm, ax_bar) = plt.subplots(1, 2, figsize=(12.2, 5.4), gridspec_kw={"width_ratios": [1.85, 1.0]}, sharey=True)

    im = ax_hm.imshow(z_mat, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
    ax_hm.set_xticks(range(len(metrics)))
    ax_hm.set_xticklabels([m[0] for m in metrics], fontweight="bold")
    ax_hm.set_yticks(range(len(depots)))
    ax_hm.set_yticklabels(labels, fontweight="bold")
    ax_hm.set_title("Actual KPI Values (Color = Normalized Performance 0–100)", loc="left", pad=10)

    for i, d in enumerate(depots):
        for j, (_, key, fmt) in enumerate(metrics):
            val = z_mat[i, j]
            txt_color = "#0f172a" if 22 < val < 82 else "#ffffff"
            ax_hm.text(j, i, fmt.format(d[key]), ha="center", va="center", color=txt_color, fontsize=9.2, fontweight="bold")

    # White cell borders
    ax_hm.set_xticks(np.arange(-0.5, len(metrics), 1), minor=True)
    ax_hm.set_yticks(np.arange(-0.5, len(depots), 1), minor=True)
    ax_hm.grid(which="minor", color="#ffffff", linewidth=2.2)
    ax_hm.tick_params(which="minor", bottom=False, left=False)

    # Composite Score bar panel (sharey already has row 0 at top from imshow)
    scores = [d["composite_score"] for d in depots]
    y_pos = np.arange(len(depots))
    bar_colors = [COLORS["teal"] if s >= 72 else (COLORS["blue"] if s >= 45 else COLORS["red"]) for s in scores]
    bars = ax_bar.barh(y_pos, scores, color=bar_colors, height=0.60, edgecolor="none")
    ax_bar.set_xlim(0, 118)
    ax_bar.set_xlabel("Composite Index (0–100)")
    ax_bar.set_title("Weighted Depot Score", loc="left", pad=10)
    ax_bar.grid(axis="x", alpha=0.8)
    ax_bar.spines["top"].set_visible(False)
    ax_bar.spines["right"].set_visible(False)

    for bar, d in zip(bars, depots):
        ax_bar.text(
            bar.get_width() + 2.0,
            bar.get_y() + bar.get_height() / 2,
            f"{d['composite_score']:.1f}  ({d['tier']})",
            va="center",
            ha="left",
            fontsize=8.3,
            fontweight="bold",
            color=COLORS["navy"],
        )

    cbar = fig.colorbar(im, ax=ax_hm, orientation="horizontal", fraction=0.05, pad=0.16, aspect=40)
    cbar.set_label("Relative Performance Score (0 = Lowest Depot, 100 = Leading Depot)", fontsize=8.5, color=COLORS["slate"])

    fig.suptitle("Depot-Level Performance Scorecard & Benchmark Ranking (Full 180 Days)", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.04, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(FIGURES_DIR / "02_depot_performance_scorecard.png", dpi=200)
    plt.close(fig)


def _chart_03_mttr_tat_decomposition(payload: dict) -> None:
    full = payload["windows"]["full_180d"]
    depots = full["depot_scorecard"]
    depot_ids = [d["depot_id"] for d in depots]
    stages_meta = [
        ("intake_queue_hrs", "Intake Queue (NVA)", "#f59e0b"),
        ("diagnostics_hrs", "Diagnostics", "#2563eb"),
        ("parts_wait_hrs", "Parts Wait (NVA)", "#dc2626"),
        ("active_repair_hrs", "Active Repair", "#0f766e"),
        ("calibration_qa_hrs", "Sensor Calib & QA", "#7c3aed"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Left: Stacked horizontal bar of 5-stage Corrective MTTR by depot
    y = np.arange(len(depot_ids))
    left = np.zeros(len(depot_ids))
    for key, label, color in stages_meta:
        vals = np.array(
            [
                next(s["corrective_mean_hrs"] for s in full["by_depot"][did]["stages"] if s["key"] == key)
                for did in depot_ids
            ]
        )
        ax1.barh(y, vals, left=left, color=color, height=0.58, label=label, edgecolor="#ffffff", linewidth=0.6)
        left += vals

    for i, (did, tot) in enumerate(zip(depot_ids, left)):
        pce = full["by_depot"][did]["kpis"]["pce_pct"]
        ax1.text(tot + 0.12, i, f"{tot:.2f}h  (PCE {pce:.0f}%)", va="center", ha="left", fontsize=8.4, fontweight="bold", color=COLORS["navy"])

    ax1.axvline(payload["targets"]["corrective_mttr_hrs"], color=COLORS["navy"], linestyle="--", linewidth=1.2, alpha=0.8)
    ax1.text(payload["targets"]["corrective_mttr_hrs"], -0.58, f"Target {payload['targets']['corrective_mttr_hrs']:.1f}h", ha="center", va="bottom", fontsize=7.8, color=COLORS["navy"], fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels(depot_ids, fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(left) * 1.28)
    ax1.set_xlabel("Mean Hours per Corrective Work Order")
    ax1.set_title("Corrective MTTR 5-Stage Decomposition by Depot", loc="left", pad=12)
    ax1.grid(axis="x", alpha=0.7)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)

    # Right: P50 vs Mean vs P90 Corrective MTTR tail comparison
    p50 = [d["corrective_mttr_p50_hrs"] for d in depots]
    mean = [d["corrective_mttr_hrs"] for d in depots]
    p90 = [d["corrective_mttr_p90_hrs"] for d in depots]
    h = 0.24
    ax2.barh(y - h, p50, height=h, color="#5eead4", label="Median (P50)")
    ax2.barh(y, mean, height=h, color=COLORS["teal"], label="Mean MTTR")
    ax2.barh(y + h, p90, height=h, color=COLORS["red"], alpha=0.88, label="Tail (P90)")
    for i, val in enumerate(p90):
        ax2.text(val + 0.15, i + h, f"{val:.1f}h", va="center", ha="left", fontsize=7.6, color=COLORS["red"], fontweight="bold")

    ax2.set_yticks(y)
    ax2.set_yticklabels(depot_ids, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(p90) * 1.18)
    ax2.set_xlabel("Hours per Unscheduled Corrective Work Order")
    ax2.set_title("Right-Skewed Repair Tail (P50 vs Mean vs P90)", loc="left", pad=12)
    ax2.grid(axis="x", alpha=0.7)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)

    fig.suptitle("Maintenance Turnaround Time (TAT) & MTTR Root-Cause Breakdown", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.04, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0.06, 1, 0.93])
    fig.savefig(FIGURES_DIR / "03_mttr_tat_stage_decomposition.png", dpi=200)
    plt.close(fig)


def _chart_04_downtime_pareto(payload: dict) -> None:
    full = payload["windows"]["full_180d"]
    pareto = full["network"]["pareto"]
    depots = full["depot_scorecard"]

    short_names = {
        "Sensor & Calibration (LiDAR/Camera/Radar)": "Sensor &\nCalibration",
        "Compute & AV Stack Software": "Compute &\nAV Stack",
        "HV Battery & Charging / Thermal": "HV Battery &\nThermal",
        "Chassis, Brakes & Tires": "Chassis,\nBrakes & Tires",
        "Doors, Cabin & Cleaning": "Doors, Cabin\n& Cleaning",
        "Connectivity & Teleoperations": "Connectivity\n& Teleops",
        "Scheduled Preventive Maintenance (PM)": "Scheduled\nPM",
    }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})

    x = np.arange(len(pareto))
    hrs = [p["total_downtime_hrs"] for p in pareto]
    cum = [p["cum_share_pct"] for p in pareto]
    bar_cols = [COLORS["amber"] if p["work_order_type"] == "Scheduled PM" else COLORS["teal"] for p in pareto]

    bars = ax1.bar(x, hrs, color=bar_cols, width=0.66, alpha=0.92)
    ax1.set_xticks(x)
    ax1.set_xticklabels([short_names.get(p["subsystem"], p["code"]) for p in pareto], fontsize=7.9)
    ax1.set_ylabel("Total Downtime Hours (180 Days)")
    ax1.set_title("Subsystem Downtime Pareto (Corrective vs. Scheduled PM)", loc="left", pad=10)
    ax1.grid(axis="y", alpha=0.7)
    ax1.spines["top"].set_visible(False)

    for b, p in zip(bars, pareto):
        if b.get_height() >= 1800:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() * 0.45, f"{p['share_pct']:.1f}%", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#ffffff")
        else:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 110, f"{p['share_pct']:.1f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=COLORS["navy"])

    ax1b = ax1.twinx()
    ax1b.plot(x, cum, color=COLORS["red"], marker="o", linewidth=2.0, markersize=4.5, label="Cumulative %")
    ax1b.axhline(80, color=COLORS["red"], linestyle="--", linewidth=1.0, alpha=0.55)
    ax1b.text(len(pareto) - 0.55, 81.8, "80%", color=COLORS["red"], fontsize=7.8, fontweight="bold", ha="right")
    ax1b.set_ylim(0, 114)
    ax1b.set_ylabel("Cumulative Share (%)", color=COLORS["red"])
    ax1b.tick_params(axis="y", colors=COLORS["red"])
    ax1b.spines["top"].set_visible(False)

    # Right: Unscheduled vs Scheduled Downtime % per depot
    dids = [d["depot_id"] for d in depots]
    u_pct = [d["unscheduled_downtime_pct"] for d in depots]
    p_pct = [d["scheduled_pm_pct"] for d in depots]
    y = np.arange(len(dids))
    ax2.barh(y, u_pct, color=COLORS["red"], alpha=0.86, height=0.56, label="Unscheduled Corrective")
    ax2.barh(y, p_pct, left=u_pct, color=COLORS["amber"], alpha=0.9, height=0.56, label="Scheduled PM")
    for i, (u, p) in enumerate(zip(u_pct, p_pct)):
        ax2.text(u + p + 0.18, i, f"{u+p:.1f}%", va="center", ha="left", fontsize=8.4, fontweight="bold", color=COLORS["navy"])

    ax2.set_yticks(y)
    ax2.set_yticklabels(dids, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(u + p for u, p in zip(u_pct, p_pct)) * 1.25)
    ax2.set_xlabel("Share of Total 24h Vehicle-Hours (%)")
    ax2.set_title("Downtime % Split by Depot (All ≤ 10% Target)", loc="left", pad=10)
    ax2.grid(axis="x", alpha=0.7)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)

    fig.suptitle("Vehicle Downtime Drivers: AV Subsystem Pareto & Depot Split", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.04, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0.05, 1, 0.93])
    fig.savefig(FIGURES_DIR / "04_downtime_pareto_subsystems.png", dpi=200)
    plt.close(fig)


def _chart_05_dispatch_root_causes(payload: dict) -> None:
    full = payload["windows"]["full_180d"]
    hm = full["shift_depot_heatmap"]
    rc = full["root_causes_by_depot"]
    mat = np.array(hm["values"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2), gridspec_kw={"width_ratios": [1.15, 1.2]})

    im = ax1.imshow(mat, cmap="RdYlGn", vmin=78, vmax=97, aspect="auto")
    ax1.set_xticks(range(len(hm["depots"])))
    ax1.set_xticklabels(hm["depots"], fontweight="bold")
    short_shifts = [s.split(" (")[0] for s in hm["shifts"]]
    ax1.set_yticks(range(len(short_shifts)))
    ax1.set_yticklabels(short_shifts, fontweight="bold")
    ax1.set_title("On-Time Dispatch Rate % (Shift × Depot)", loc="left", pad=10)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            tc = "#0f172a" if 83 < v < 94.5 else "#ffffff"
            ax1.text(j, i, f"{v:.1f}%", ha="center", va="center", color=tc, fontsize=8.8, fontweight="bold")
    ax1.set_xticks(np.arange(-0.5, mat.shape[1], 1), minor=True)
    ax1.set_yticks(np.arange(-0.5, mat.shape[0], 1), minor=True)
    ax1.grid(which="minor", color="#ffffff", linewidth=2.0)
    ax1.tick_params(which="minor", bottom=False, left=False)
    cbar = fig.colorbar(im, ax=ax1, orientation="horizontal", fraction=0.06, pad=0.18, aspect=30)
    cbar.set_label("On-Time Dispatch % (Grace ≤ 5 min)", fontsize=8.3, color=COLORS["slate"])

    # Right: Stacked horizontal bar of Late/Missed root-cause share by depot
    cause_colors = {
        "Pre-Trip Sensor Calibration Fail": COLORS["purple"],
        "Charging Queue Delay": COLORS["sky"],
        "Late Return from Maintenance": COLORS["red"],
        "Bay/Staging Congestion": COLORS["amber"],
        "Software OTA Hold": COLORS["slate"],
    }
    depots = rc["depots"]
    y = np.arange(len(depots))
    left = np.zeros(len(depots))
    for cause in rc["causes"]:
        vals = np.array([row["shares_pct"][cause] for row in rc["rows"]])
        ax2.barh(y, vals, left=left, height=0.58, color=cause_colors.get(cause, COLORS["muted"]), label=cause, edgecolor="#ffffff", linewidth=0.5)
        left += vals

    ax2.set_yticks(y)
    ax2.set_yticklabels(depots, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, 100)
    ax2.set_xlabel("Share of Late / Missed Dispatches (%)")
    ax2.set_title("Delay & Missed-Dispatch Root Causes by Depot", loc="left", pad=10)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.48, -0.17), ncol=2, fontsize=7.8)

    fig.suptitle("On-Time Dispatch Performance & Operational Root-Cause Mix", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.04, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0.06, 1, 0.93])
    fig.savefig(FIGURES_DIR / "05_ontime_dispatch_root_causes.png", dpi=200)
    plt.close(fig)


def _chart_06_optimization_scenarios(payload: dict) -> None:
    sim_n = payload["simulator"]["scenarios_network"]
    sim_l = payload["simulator"]["scenarios_lagging"]
    order = ["baseline", "conservative", "base", "ambitious"]
    labels = ["Baseline\n(As-Is)", "Conservative\n(All 6)", "Base Rec.\n(All 6)", "Ambitious\n(All 6)", "Base Rec.\n(Lagging 3)"]
    scens = [sim_n[k] for k in order] + [sim_l["base"]]

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13.2, 4.9))
    x = np.arange(len(labels))
    bar_cols = [COLORS["slate"], COLORS["sky"], COLORS["teal"], COLORS["emerald"], COLORS["purple"]]

    # 1. Readiness %
    r_vals = [s["readiness_new_pct"] for s in scens]
    r_err_lo = [s["readiness_new_pct"] - (s["readiness_base_pct"] + s["readiness_delta_pp_ci95"][0]) for s in scens]
    r_err_hi = [(s["readiness_base_pct"] + s["readiness_delta_pp_ci95"][1]) - s["readiness_new_pct"] for s in scens]
    r_err_lo[0] = r_err_hi[0] = 0.0
    ax1.bar(x, r_vals, color=bar_cols, width=0.62, yerr=[r_err_lo, r_err_hi], capsize=3.5, error_kw={"elinewidth": 1.1, "ecolor": "#0f172a"})
    ax1.axhline(payload["targets"]["readiness_rate_pct"], color=COLORS["navy"], linestyle="--", linewidth=1.0, alpha=0.7)
    for i, v in enumerate(r_vals):
        ax1.text(i, v + 0.35, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=COLORS["navy"])
    ax1.set_ylim(82, max(r_vals) + 2.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=7.6)
    ax1.set_title("Projected Readiness Rate %", loc="left", pad=8)
    ax1.grid(axis="y", alpha=0.7)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # 2. Corrective MTTR (h)
    m_vals = [s["mttr_new_hrs"] for s in scens]
    ax2.bar(x, m_vals, color=bar_cols, width=0.62)
    ax2.axhline(payload["targets"]["corrective_mttr_hrs"], color=COLORS["navy"], linestyle="--", linewidth=1.0, alpha=0.7)
    ax2.text(len(x) - 0.55, payload["targets"]["corrective_mttr_hrs"] + 0.08, "Target ≤ 4.5h", ha="right", va="bottom", fontsize=7.5, color=COLORS["navy"], fontweight="bold")
    for i, v in enumerate(m_vals):
        ax2.text(i, v - 0.35, f"{v:.2f}h", ha="center", va="top", fontsize=8.0, fontweight="bold", color="#ffffff")
    ax2.set_ylim(0, max(m_vals) * 1.24)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=7.6)
    ax2.set_title("Projected Corrective MTTR (h)", loc="left", pad=8)
    ax2.grid(axis="y", alpha=0.7)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # 3. Annualized Fleet-Hours Unlocked (95% CI)
    h_vals = [s["annualized_hrs_unlocked"] / 1000.0 for s in scens]
    h_lo = [(s["annualized_hrs_unlocked"] - s["annualized_hrs_ci95"][0]) / 1000.0 for s in scens]
    h_hi = [(s["annualized_hrs_ci95"][1] - s["annualized_hrs_unlocked"]) / 1000.0 for s in scens]
    h_lo[0] = h_hi[0] = 0.0
    ax3.bar(x, h_vals, color=bar_cols, width=0.62, yerr=[h_lo, h_hi], capsize=3.5, error_kw={"elinewidth": 1.1, "ecolor": "#0f172a"})
    for i, (v, s) in enumerate(zip(h_vals, scens)):
        lbl = "0k" if i == 0 else f"{v:.0f}k\n(+{s['equiv_ready_vehicles']:.1f} AVs)"
        ax3.text(i, v + h_hi[i] + 2.8, lbl, ha="center", va="bottom", fontsize=7.3, fontweight="bold", color=COLORS["navy"])
    ax3.set_ylim(0, max(h + hi for h, hi in zip(h_vals, h_hi)) * 1.28)
    ax3.set_xticks(x)
    ax3.set_xticklabels(labels, fontsize=7.6)
    ax3.set_title("Annualized Fleet-Hours Unlocked (k)", loc="left", pad=8)
    ax3.grid(axis="y", alpha=0.7)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    fig.suptitle("Counterfactual Depot Optimization Scenarios (300-Iter Bootstrap 95% CIs)", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.04, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIGURES_DIR / "06_optimization_scenarios_impact.png", dpi=200)
    plt.close(fig)


def _chart_07_ca_regulatory_benchmark(payload: dict) -> None:
    reg = payload["regulatory_benchmark"]
    cpuc = reg["cpuc_monthly"]
    dmv = reg["dmv_series"]
    prov = reg["provenance"]

    months = pd.to_datetime(cpuc["months"] + "-01" if isinstance(cpuc["months"], str) else [m + "-01" for m in cpuc["months"]])
    pmi_m = [v / 1e6 for v in cpuc["passenger_miles"]]

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.4, 5.2), gridspec_kw={"width_ratios": [1.35, 1.15, 1.1]})

    # Panel 1: Real CA CPUC Monthly Passenger-Miles (Deployment Program)
    ax1.fill_between(months, pmi_m, color="#ccfbf1", alpha=0.85)
    ax1.plot(months, pmi_m, color=COLORS["teal"], linewidth=2.3, label="Deployment Passenger-Miles (M)")
    aug23 = pd.Timestamp("2023-08-01")
    ax1.axvline(aug23, color=COLORS["slate"], linestyle="--", linewidth=1.1, alpha=0.75)
    ax1.text(aug23 + pd.Timedelta(days=18), max(pmi_m) * 0.90, "Aug 2023:\nUnrestricted\nDriverless", fontsize=7.2, color=COLORS["slate"], fontweight="bold", va="top")
    ax1.text(months[-1], pmi_m[-1] + 0.35, f"{pmi_m[-1]:.1f}M", ha="right", va="bottom", fontsize=8.0, fontweight="bold", color=COLORS["teal"])
    ax1.set_ylim(0, max(pmi_m) * 1.18)
    ax1.set_ylabel("Monthly Passenger-Miles (Millions)")
    ax1.set_title("CA CPUC Commercial Scaling\n(Waymo Deployment; Real Data)", loc="left", pad=8, fontsize=10.5)
    ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=9))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b\n'%y"))
    ax1.grid(axis="y", alpha=0.7)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel 2: Real CA DMV Annual Testing Miles (Drivered + Driverless, Millions)
    yrs = np.array(dmv["years"])
    w = 0.36
    waymo_drv = np.array(dmv["waymo_drivered_miles"]) / 1e6
    waymo_dl = np.array(dmv["waymo_driverless_miles"]) / 1e6
    zoox_drv = np.array(dmv["zoox_drivered_miles"]) / 1e6
    zoox_dl = np.array(dmv["zoox_driverless_miles"]) / 1e6

    ax2.bar(yrs - w / 2, waymo_drv, width=w, color=COLORS["blue"], label="Waymo Drivered")
    ax2.bar(yrs - w / 2, waymo_dl, bottom=waymo_drv, width=w, color=COLORS["sky"], label="Waymo Driverless")
    ax2.bar(yrs + w / 2, zoox_drv, width=w, color=COLORS["teal"], label="Zoox Drivered")
    ax2.bar(yrs + w / 2, zoox_dl, bottom=zoox_drv, width=w, color=COLORS["teal_light"], label="Zoox Driverless")
    for i, y in enumerate(yrs):
        wt = waymo_drv[i] + waymo_dl[i]
        zt = zoox_drv[i] + zoox_dl[i]
        ax2.text(y - w / 2, wt + 0.08, f"{wt:.2f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color=COLORS["blue"])
        ax2.text(y + w / 2, zt + 0.08, f"{zt:.2f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color=COLORS["teal"])
    ax2.set_xticks(yrs)
    ax2.set_ylim(0, max(waymo_drv + waymo_dl) * 1.34)
    ax2.set_ylabel("Annual Testing Miles (Millions)")
    ax2.set_title("CA DMV Testing Permit Miles\n(Zoox vs. Waymo, 2021–2024)", loc="left", pad=8, fontsize=10.5)
    ax2.grid(axis="y", alpha=0.7)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, 0.99), fontsize=7.2, ncol=2)

    # Panel 3: Zoox Driverless Scaling + Fleet Count (2021-2024)
    z_dl_k = np.array(dmv["zoox_driverless_miles"]) / 1e3
    z_veh = dmv["zoox_driverless_vehicles"]
    bars3 = ax3.bar(yrs, z_dl_k, width=0.52, color=COLORS["emerald"], alpha=0.9)
    for b, val, veh in zip(bars3, z_dl_k, z_veh):
        lbl = "0k" if val == 0 else f"{val:.1f}k mi\n({int(veh)} AVs)"
        ax3.text(b.get_x() + b.get_width() / 2, val + 1.1, lbl, ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=COLORS["navy"])
    ax3.set_xticks(yrs)
    ax3.set_ylim(0, max(z_dl_k) * 1.32)
    ax3.set_ylabel("Driverless Test Miles (Thousands)")
    ax3.set_title("Zoox Driverless Testing Ramp\n(CA DMV Public-Road Miles)", loc="left", pad=8, fontsize=10.5)
    ax3.grid(axis="y", alpha=0.7)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    fig.suptitle("Real California AV Regulatory Benchmark — CA CPUC & CA DMV (Zoox vs. Waymo)", fontsize=13.5, fontweight="bold", color=COLORS["navy"], x=0.03, ha="left", y=0.97)
    fig.text(
        0.03,
        0.018,
        f"Sources: {prov['cpuc_citation']} ({prov['cpuc_date_range']}); {prov['dmv_source']}.\n"
        "Note: CPUC Deployment excludes Pilot operators (Zoox). CA DMV Testing excludes commercial Deployment miles, and raw MPI is not a direct safety leaderboard.",
        fontsize=7.6,
        color=COLORS["slate"],
    )
    plt.tight_layout(rect=[0, 0.07, 1, 0.91])
    fig.savefig(FIGURES_DIR / "07_ca_regulatory_benchmark_zoox_waymo.png", dpi=200)
    plt.close(fig)


def generate_all_charts(payload: dict) -> None:
    """Generate all 7 publication-quality PNG charts under reports/figures/."""
    ensure_directories()
    _apply_base_style()
    _chart_01_readiness_utilization_trends(payload)
    _chart_02_depot_scorecard(payload)
    _chart_03_mttr_tat_decomposition(payload)
    _chart_04_downtime_pareto(payload)
    _chart_05_dispatch_root_causes(payload)
    _chart_06_optimization_scenarios(payload)
    _chart_07_ca_regulatory_benchmark(payload)
    print(f"[charts] Generated 7 high-DPI PNG figures in {FIGURES_DIR}")
