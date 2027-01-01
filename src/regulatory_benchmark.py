"""Real-data California AV regulatory benchmark analytics (CA CPUC & CA DMV)."""

from __future__ import annotations

import json

import pandas as pd

from src.config import CPUC_CSV_PATH, CPUC_META_PATH, DMV_CSV_PATH
from src.database import _load_cpuc_normalized_df


def build_regulatory_benchmark_payload() -> dict:
    """Build complete real-data CA CPUC + CA DMV benchmark section for dashboard & report."""
    dmv_df = pd.read_csv(DMV_CSV_PATH).sort_values(["report_year", "operator_short"]).reset_index(drop=True)
    cpuc_df = _load_cpuc_normalized_df(CPUC_CSV_PATH)
    cpuc_meta = json.loads(CPUC_META_PATH.read_text(encoding="utf-8"))

    col_meta = cpuc_meta.get("columns", {}).get("Monthly distance traveled by robotaxi passengers", {})

    # DMV annual records & Zoox/Waymo comparisons
    dmv_rows = dmv_df.to_dict(orient="records")
    zoox = dmv_df[dmv_df["operator_short"] == "Zoox"].set_index("report_year")
    waymo = dmv_df[dmv_df["operator_short"] == "Waymo"].set_index("report_year")

    zoox_23_drv = int(zoox.loc[2023, "drivered_miles"])
    zoox_24_drv = int(zoox.loc[2024, "drivered_miles"])
    zoox_drv_yoy_pct = (zoox_24_drv - zoox_23_drv) / zoox_23_drv * 100.0

    zoox_23_dless = int(zoox.loc[2023, "driverless_miles"])
    zoox_24_dless = int(zoox.loc[2024, "driverless_miles"])
    zoox_dless_yoy_pct = (zoox_24_dless - zoox_23_dless) / zoox_23_dless * 100.0

    # CPUC monthly & annual summaries
    latest_row = cpuc_df.iloc[-1]
    peak_idx = cpuc_df["passenger_miles"].idxmax()
    peak_row = cpuc_df.loc[peak_idx]
    cum_pkm = float(cpuc_df["passenger_km"].sum())
    cum_pmi = float(cpuc_df["passenger_miles"].sum())

    # Compare Sep 2023 (first full unrestricted commercial month) and Aug 2023 (partial month) vs latest month
    aug23_row = cpuc_df[cpuc_df["month_date"] == "2023-08"].iloc[0]
    scale_since_aug23 = float(latest_row["passenger_miles"] / aug23_row["passenger_miles"])
    sep23_row = cpuc_df[cpuc_df["month_date"] == "2023-09"].iloc[0]
    scale_since_sep23 = float(latest_row["passenger_miles"] / sep23_row["passenger_miles"])
    may25_df = cpuc_df[cpuc_df["month_date"] == "2025-05"]
    jun25_df = cpuc_df[cpuc_df["month_date"] == "2025-06"]
    cpuc_jun2025_mom_pct = (
        float((jun25_df.iloc[0]["passenger_miles"] - may25_df.iloc[0]["passenger_miles"]) / may25_df.iloc[0]["passenger_miles"] * 100.0)
        if len(may25_df) > 0 and len(jun25_df) > 0
        else None
    )
    zoox_23_mpi = float(zoox.loc[2023, "miles_per_disengagement"])
    zoox_24_mpi = float(zoox.loc[2024, "miles_per_disengagement"])
    zoox_mpi_yoy_pct = (zoox_24_mpi - zoox_23_mpi) / zoox_23_mpi * 100.0 if zoox_23_mpi > 0 else None

    annual_cpuc = (
        cpuc_df.groupby("year", as_index=False)
        .agg(
            months=("month_date", "count"),
            passenger_km=("passenger_km", "sum"),
            passenger_miles=("passenger_miles", "sum"),
            avg_monthly_miles=("passenger_miles", "mean"),
        )
        .sort_values("year")
    )

    # YoY growth for latest month vs same month prior year (e.g. 2026-09 vs 2025-09)
    latest_month = str(latest_row["month_date"])
    prior_yr_month = f"{int(latest_month[:4]) - 1}{latest_month[4:]}"
    prior_match = cpuc_df[cpuc_df["month_date"] == prior_yr_month]
    latest_yoy_pct = (
        float((latest_row["passenger_miles"] - prior_match.iloc[0]["passenger_miles"]) / prior_match.iloc[0]["passenger_miles"] * 100.0)
        if len(prior_match) > 0
        else None
    )

    years = sorted(dmv_df["report_year"].unique().tolist())

    def _series_for(op_df: pd.DataFrame, col: str) -> list:
        return [float(op_df.loc[y, col]) if y in op_df.index else 0.0 for y in years]

    return {
        "provenance": {
            "cpuc_title": cpuc_meta.get("chart", {}).get("title", "Monthly distance traveled by passengers in CA self-driving taxis"),
            "cpuc_citation": col_meta.get("citationShort", "California Public Utilities Commission (2026) – Our World in Data"),
            "cpuc_source_url": cpuc_meta.get("chart", {}).get("originalChartUrl", "https://ourworldindata.org/grapher/passenger-kilometers-traveled-self-driving-taxis"),
            "cpuc_last_updated": col_meta.get("lastUpdated", ""),
            "cpuc_date_downloaded": cpuc_meta.get("dateDownloaded", ""),
            "cpuc_date_range": f"{cpuc_df['month_date'].min()} to {cpuc_df['month_date'].max()}",
            "cpuc_months": int(len(cpuc_df)),
            "cpuc_scope_note": (
                "Tracks CPUC Deployment Program (fare-charging commercial rides: Waymo + Cruise through Oct 2023; "
                "Waymo only after Cruise suspension). Pilot program operators (Zoox, Nuro, WeRide, Tensor) are excluded "
                "by CPUC Deployment program rules."
            ),
            "dmv_source": "California DMV Annual Autonomous Vehicle Disengagement Reports (2021–2024)",
            "dmv_portal_url": "https://www.dmv.ca.gov/portal/vehicle-industry-services/autonomous-vehicles/",
            "dmv_rows": int(len(dmv_df)),
            "dmv_scope_note": (
                "Covers public-road Testing Permits only (Dec 1 – Nov 30 annual cycles). Commercial Deployment miles "
                "are reported separately to CPUC and excluded from DMV disengagement tables."
            ),
        },
        "headlines": {
            "zoox_2024_drivered_miles": zoox_24_drv,
            "zoox_2024_drivered_yoy_pct": round(zoox_drv_yoy_pct, 1),
            "zoox_2024_driverless_miles": zoox_24_dless,
            "zoox_2024_driverless_yoy_pct": round(zoox_dless_yoy_pct, 1),
            "zoox_2024_driverless_vehicles": int(zoox.loc[2024, "driverless_vehicles"]),
            "zoox_2023_driverless_vehicles": int(zoox.loc[2023, "driverless_vehicles"]),
            "zoox_2024_mpi": float(zoox.loc[2024, "miles_per_disengagement"]),
            "waymo_2024_mpi": float(waymo.loc[2024, "miles_per_disengagement"]),
            "waymo_2024_drivered_miles": int(waymo.loc[2024, "drivered_miles"]),
            "waymo_2024_driverless_miles": int(waymo.loc[2024, "driverless_miles"]),
            "waymo_2024_driverless_vehicles": int(waymo.loc[2024, "driverless_vehicles"]),
            "cpuc_latest_month": latest_month,
            "cpuc_latest_passenger_km": round(float(latest_row["passenger_km"]), 1),
            "cpuc_latest_passenger_miles": round(float(latest_row["passenger_miles"]), 1),
            "cpuc_latest_yoy_pct": round(latest_yoy_pct, 1) if latest_yoy_pct is not None else None,
            "cpuc_peak_month": str(peak_row["month_date"]),
            "cpuc_peak_passenger_miles": round(float(peak_row["passenger_miles"]), 1),
            "cpuc_cumulative_passenger_km": round(cum_pkm, 1),
            "cpuc_cumulative_passenger_miles": round(cum_pmi, 1),
            "cpuc_scale_since_aug2023_x": round(scale_since_aug23, 1),
            "cpuc_scale_since_sep2023_x": round(scale_since_sep23, 1),
            "cpuc_jun2025_mom_pct": round(cpuc_jun2025_mom_pct, 1) if cpuc_jun2025_mom_pct is not None else None,
            "zoox_2024_mpi_yoy_pct": round(zoox_mpi_yoy_pct, 1) if zoox_mpi_yoy_pct is not None else None,
        },
        "cpuc_monthly": {
            "months": cpuc_df["month_date"].tolist(),
            "passenger_km": [round(float(x), 1) for x in cpuc_df["passenger_km"].tolist()],
            "passenger_miles": [round(float(x), 1) for x in cpuc_df["passenger_miles"].tolist()],
            "carrier_mix_note": cpuc_df["carrier_mix_note"].tolist(),
        },
        "cpuc_annual": [
            {
                "year": int(r.year),
                "months": int(r.months),
                "passenger_km": round(float(r.passenger_km), 1),
                "passenger_miles": round(float(r.passenger_miles), 1),
                "avg_monthly_miles": round(float(r.avg_monthly_miles), 1),
            }
            for r in annual_cpuc.itertuples(index=False)
        ],
        "dmv_annual": dmv_rows,
        "dmv_series": {
            "years": years,
            "zoox_drivered_miles": _series_for(zoox, "drivered_miles"),
            "waymo_drivered_miles": _series_for(waymo, "drivered_miles"),
            "zoox_driverless_miles": _series_for(zoox, "driverless_miles"),
            "waymo_driverless_miles": _series_for(waymo, "driverless_miles"),
            "zoox_disengagements": _series_for(zoox, "disengagements"),
            "waymo_disengagements": _series_for(waymo, "disengagements"),
            "zoox_mpi": _series_for(zoox, "miles_per_disengagement"),
            "waymo_mpi": _series_for(waymo, "miles_per_disengagement"),
            "zoox_driverless_vehicles": _series_for(zoox, "driverless_vehicles"),
            "waymo_driverless_vehicles": _series_for(waymo, "driverless_vehicles"),
        },
        "operational_bridge": [
            {
                "regulatory_metric": "CPUC Monthly Passenger-Miles (Deployment)",
                "real_signal": f"{latest_row['passenger_miles']/1e6:.2f}M mi/mo ({latest_month}, {scale_since_sep23:.1f}× since full-month Sep 2023; {scale_since_aug23:.1f}× vs partial Aug 2023)",
                "internal_depot_kpi": "Fleet Utilization Rate (18h Window)",
                "depot_link": "Higher passenger demand requires high active-service share without overloading evening DC fast chargers.",
            },
            {
                "regulatory_metric": "DMV Driverless Testing Fleet & Miles",
                "real_signal": f"Zoox: 0 → 11.3k → 37.8k mi ({int(zoox.loc[2023,'driverless_vehicles'])} → {int(zoox.loc[2024,'driverless_vehicles'])} AVs)",
                "internal_depot_kpi": "Vehicle Readiness & Pre-Shift Gate %",
                "depot_link": "Scaling driverless pods multiplies depot pre-trip sensor calibration gates and staging checks per shift.",
            },
            {
                "regulatory_metric": "DMV Miles Per Disengagement (MPI)",
                "real_signal": f"2024: Zoox {zoox.loc[2024,'miles_per_disengagement']:,.0f} vs. Waymo {waymo.loc[2024,'miles_per_disengagement']:,.0f} mi",
                "internal_depot_kpi": "Corrective MTTR & Subsystem Downtime",
                "depot_link": "On-road sensor/compute faults trigger depot intake, log triage, repair, and recalibration cycles.",
            },
            {
                "regulatory_metric": "Commercial Transition (Testing → Deployment)",
                "real_signal": "Waymo testing miles ↓ as bulk of ops shifted to CPUC Deployment",
                "internal_depot_kpi": "On-Time Dispatch & Bay Saturation",
                "depot_link": "Moving from R&D testing to commercial SLAs shifts the bottleneck from engineering to depot turnaround speed.",
            },
        ],
        "dmv_caveat": (
            "CA DMV explicitly warns that raw Miles Per Disengagement (MPI) is NOT a direct safety leaderboard across operators. "
            "Companies operate in different Operational Design Domains (e.g., dense downtown SF vs. structured test routes), apply "
            "different internal safety-driver takeover thresholds, and exclude commercial Deployment miles from Testing Permit filings."
        ),
    }
