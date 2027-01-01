"""Central configuration for the Fleet Readiness & Depot Performance Dashboard."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
DATA_EXTERNAL_DIR = ROOT_DIR / "data" / "external"
DATA_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
SQL_DIR = ROOT_DIR / "sql"
DASHBOARD_DIR = ROOT_DIR / "dashboard"
DASHBOARD_DATA_DIR = DASHBOARD_DIR / "data"
DASHBOARD_VENDOR_DIR = DASHBOARD_DIR / "vendor"
REPORTS_DIR = ROOT_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

CPUC_CSV_PATH = DATA_EXTERNAL_DIR / "owid_cpuc_monthly_pkm.csv"
CPUC_META_PATH = DATA_EXTERNAL_DIR / "owid_cpuc_monthly_pkm.metadata.json"
DMV_CSV_PATH = DATA_EXTERNAL_DIR / "ca_dmv_annual_testing.csv"

SQLITE_DB_PATH = DATA_PROCESSED_DIR / "fleet_ops.sqlite"
SQL_VIEWS_PATH = SQL_DIR / "kpi_views.sql"
DASHBOARD_JSON_PATH = DATA_PROCESSED_DIR / "dashboard_data.json"
DASHBOARD_PUBLIC_JSON_PATH = DASHBOARD_DATA_DIR / "dashboard_data.json"
DASHBOARD_JS_PATH = DASHBOARD_DATA_DIR / "dashboard_data.js"
REPORT_MD_PATH = REPORTS_DIR / "fleet_readiness_executive_report.md"

RANDOM_SEED = 42
SIM_START_DATE = "2026-06-01"
SIM_DAYS = 180  # 2026-06-01 through 2026-11-27 (~26 weeks)
OPERATING_WINDOW_HRS = 18.0  # Nominal commercial service day (06:00 - 00:00)

# Network SLA / Operational Targets
TARGETS = {
    "readiness_rate_pct": 88.0,
    "corrective_mttr_hrs": 4.5,
    "fleet_utilization_pct": 68.0,
    "maint_tat_hrs": 4.0,
    "downtime_pct": 4.5,
    "ontime_dispatch_pct": 94.0,
    "pre_shift_ready_pct": 92.0,
}

# Composite Depot Performance Index Weights (sum to 1.0)
COMPOSITE_WEIGHTS = {
    "readiness_rate_pct": 0.25,
    "corrective_mttr_hrs": 0.18,
    "fleet_utilization_pct": 0.15,
    "maint_tat_hrs": 0.12,
    "downtime_pct": 0.12,
    "ontime_dispatch_pct": 0.18,
}

# 6 Autonomous Vehicle Depots across 4 markets (200 total purpose-built AVs)
DEPOTS = [
    {
        "depot_id": "FCS-01",
        "depot_name": "Foster City HQ Depot",
        "market": "SF Bay Area",
        "city": "Foster City, CA",
        "vehicle_count": 35,
        "maintenance_bays": 14,
        "dc_fast_chargers": 20,
        "tech_headcount": 28,
        "archetype": "Benchmark HQ Hub",
        "odd_profile": "Suburban / Arterial Benchmark",
        # Simulation tuning parameters
        "fault_rate_mult": 0.72,
        "pm_interval_days": 14,
        "intake_scale": 0.62,
        "diag_scale": 0.78,
        "parts_wait_prob": 0.12,
        "parts_wait_scale": 0.65,
        "repair_scale": 0.80,
        "calib_scale": 0.78,
        "active_service_target": 0.69,  # fraction of 18h operating window when available
        "charging_hrs_mean": 1.65,
        "base_delay_prob": 0.045,
        "weekend_demand_mult": 0.96,
        "gen32_share": 0.60,
    },
    {
        "depot_id": "LAS-01",
        "depot_name": "Las Vegas Strip South",
        "market": "Las Vegas",
        "city": "Las Vegas, NV",
        "vehicle_count": 45,
        "maintenance_bays": 14,
        "dc_fast_chargers": 24,
        "tech_headcount": 32,
        "archetype": "High-Throughput Commercial",
        "odd_profile": "Resort Corridor / High Heat",
        "fault_rate_mult": 0.90,
        "pm_interval_days": 12,
        "intake_scale": 0.88,
        "diag_scale": 0.92,
        "parts_wait_prob": 0.18,
        "parts_wait_scale": 0.85,
        "repair_scale": 0.92,
        "calib_scale": 0.90,
        "active_service_target": 0.76,
        "charging_hrs_mean": 1.95,
        "base_delay_prob": 0.068,
        "weekend_demand_mult": 1.16,
        "gen32_share": 0.56,
    },
    {
        "depot_id": "SFO-01",
        "depot_name": "San Francisco SoMa Hub",
        "market": "SF Bay Area",
        "city": "San Francisco, CA",
        "vehicle_count": 40,
        "maintenance_bays": 12,
        "dc_fast_chargers": 22,
        "tech_headcount": 26,
        "archetype": "Dense Urban ODD",
        "odd_profile": "High-Density Urban / Hills",
        "fault_rate_mult": 1.16,
        "pm_interval_days": 13,
        "intake_scale": 1.15,
        "diag_scale": 1.05,
        "parts_wait_prob": 0.24,
        "parts_wait_scale": 1.05,
        "repair_scale": 1.02,
        "calib_scale": 1.20,
        "active_service_target": 0.72,
        "charging_hrs_mean": 1.85,
        "base_delay_prob": 0.088,
        "weekend_demand_mult": 1.02,
        "gen32_share": 0.45,
    },
    {
        "depot_id": "SEA-01",
        "depot_name": "Seattle Rainier Depot",
        "market": "Pacific NW",
        "city": "Seattle, WA",
        "vehicle_count": 25,
        "maintenance_bays": 8,
        "dc_fast_chargers": 14,
        "tech_headcount": 16,
        "archetype": "Wet-Weather ODD",
        "odd_profile": "Rain / Low-Visibility Urban",
        "fault_rate_mult": 1.22,
        "pm_interval_days": 13,
        "intake_scale": 1.20,
        "diag_scale": 1.10,
        "parts_wait_prob": 0.26,
        "parts_wait_scale": 1.15,
        "repair_scale": 1.04,
        "calib_scale": 1.32,
        "active_service_target": 0.65,
        "charging_hrs_mean": 1.75,
        "base_delay_prob": 0.105,
        "weekend_demand_mult": 0.92,
        "gen32_share": 0.40,
    },
    {
        "depot_id": "LAS-02",
        "depot_name": "Las Vegas Henderson Annex",
        "market": "Las Vegas",
        "city": "Henderson, NV",
        "vehicle_count": 30,
        "maintenance_bays": 8,
        "dc_fast_chargers": 16,
        "tech_headcount": 17,
        "archetype": "Spares & Bay-Constrained",
        "odd_profile": "Overflow / Heavy Maint Annex",
        "fault_rate_mult": 1.26,
        "pm_interval_days": 14,
        "intake_scale": 1.75,
        "diag_scale": 1.18,
        "parts_wait_prob": 0.40,
        "parts_wait_scale": 1.75,
        "repair_scale": 1.14,
        "calib_scale": 1.12,
        "active_service_target": 0.62,
        "charging_hrs_mean": 1.92,
        "base_delay_prob": 0.130,
        "weekend_demand_mult": 1.12,
        "gen32_share": 0.30,
    },
    {
        "depot_id": "AUS-01",
        "depot_name": "Austin East Ramp-Up",
        "market": "Texas",
        "city": "Austin, TX",
        "vehicle_count": 25,
        "maintenance_bays": 7,
        "dc_fast_chargers": 12,
        "tech_headcount": 14,
        "archetype": "Expansion Ramp-Up",
        "odd_profile": "Mixed Urban / Early Rollout",
        "fault_rate_mult": 1.38,
        "pm_interval_days": 15,
        "intake_scale": 1.55,
        "diag_scale": 1.42,
        "parts_wait_prob": 0.35,
        "parts_wait_scale": 1.45,
        "repair_scale": 1.30,
        "calib_scale": 1.30,
        "active_service_target": 0.59,
        "charging_hrs_mean": 1.88,
        "base_delay_prob": 0.138,
        "weekend_demand_mult": 1.05,
        "gen32_share": 0.32,
    },
]

LAGGING_DEPOT_IDS = ["AUS-01", "LAS-02", "SEA-01"]

# 7 Autonomous Vehicle Subsystems
SUBSYSTEMS = [
    {
        "name": "Sensor & Calibration (LiDAR/Camera/Radar)",
        "code": "SENS",
        "work_order_type": "Unscheduled Corrective",
        "share": 0.25,
        "intake_hrs": 0.72,
        "diag_hrs": 0.65,
        "parts_wait_hrs": 1.45,
        "parts_mult": 1.00,
        "repair_hrs": 1.30,
        "calib_hrs": 0.98,
        "severity_probs": [0.25, 0.55, 0.20],  # Minor / Major / Critical
    },
    {
        "name": "Compute & AV Stack Software",
        "code": "COMP",
        "work_order_type": "Unscheduled Corrective",
        "share": 0.19,
        "intake_hrs": 0.65,
        "diag_hrs": 0.95,
        "parts_wait_hrs": 0.95,
        "parts_mult": 0.55,
        "repair_hrs": 0.90,
        "calib_hrs": 0.72,
        "severity_probs": [0.35, 0.50, 0.15],
    },
    {
        "name": "HV Battery & Charging / Thermal",
        "code": "BATT",
        "work_order_type": "Unscheduled Corrective",
        "share": 0.16,
        "intake_hrs": 0.85,
        "diag_hrs": 0.82,
        "parts_wait_hrs": 2.40,
        "parts_mult": 1.35,
        "repair_hrs": 1.75,
        "calib_hrs": 0.42,
        "severity_probs": [0.15, 0.48, 0.37],
    },
    {
        "name": "Chassis, Brakes & Tires",
        "code": "CHAS",
        "work_order_type": "Unscheduled Corrective",
        "share": 0.16,
        "intake_hrs": 0.78,
        "diag_hrs": 0.52,
        "parts_wait_hrs": 1.90,
        "parts_mult": 1.25,
        "repair_hrs": 1.65,
        "calib_hrs": 0.38,
        "severity_probs": [0.22, 0.56, 0.22],
    },
    {
        "name": "Doors, Cabin & Cleaning",
        "code": "CABN",
        "work_order_type": "Unscheduled Corrective",
        "share": 0.15,
        "intake_hrs": 0.52,
        "diag_hrs": 0.32,
        "parts_wait_hrs": 0.75,
        "parts_mult": 0.55,
        "repair_hrs": 0.85,
        "calib_hrs": 0.18,
        "severity_probs": [0.65, 0.30, 0.05],
    },
    {
        "name": "Connectivity & Teleoperations",
        "code": "TELE",
        "work_order_type": "Unscheduled Corrective",
        "share": 0.09,
        "intake_hrs": 0.58,
        "diag_hrs": 0.70,
        "parts_wait_hrs": 0.90,
        "parts_mult": 0.70,
        "repair_hrs": 0.78,
        "calib_hrs": 0.40,
        "severity_probs": [0.40, 0.48, 0.12],
    },
]

PM_SUBSYSTEM = {
    "name": "Scheduled Preventive Maintenance (PM)",
    "code": "PREV",
    "work_order_type": "Scheduled PM",
    "intake_hrs": 0.28,
    "diag_hrs": 0.30,
    "parts_wait_hrs": 0.15,
    "parts_mult": 0.18,
    "repair_hrs": 1.35,
    "calib_hrs": 0.48,
}

SHIFTS = [
    {"shift_name": "Morning Peak (06-10)", "start_hour": 6, "end_hour": 10, "demand_mult": 1.18, "dispatch_prob": 0.88},
    {"shift_name": "Midday (10-15)", "start_hour": 10, "end_hour": 15, "demand_mult": 0.92, "dispatch_prob": 0.80},
    {"shift_name": "Evening Peak (15-20)", "start_hour": 15, "end_hour": 20, "demand_mult": 1.28, "dispatch_prob": 0.90},
    {"shift_name": "Late Night (20-01)", "start_hour": 20, "end_hour": 24, "demand_mult": 0.84, "dispatch_prob": 0.62},
]

DELAY_ROOT_CAUSES = [
    "Pre-Trip Sensor Calibration Fail",
    "Charging Queue Delay",
    "Late Return from Maintenance",
    "Bay/Staging Congestion",
    "Software OTA Hold",
]

# Counterfactual optimization presets (matching Python & JS simulator)
OPTIMIZATION_SCENARIOS = {
    "baseline": {
        "label": "Baseline (As-Is)",
        "parts_intake_reduction": 0.0,
        "calibration_diag_reduction": 0.0,
        "fault_freq_reduction": 0.0,
        "dispatch_staging_reduction": 0.0,
    },
    "conservative": {
        "label": "Conservative",
        "parts_intake_reduction": 0.20,
        "calibration_diag_reduction": 0.15,
        "fault_freq_reduction": 0.08,
        "dispatch_staging_reduction": 0.20,
    },
    "base": {
        "label": "Base (Recommended)",
        "parts_intake_reduction": 0.40,
        "calibration_diag_reduction": 0.30,
        "fault_freq_reduction": 0.15,
        "dispatch_staging_reduction": 0.38,
    },
    "ambitious": {
        "label": "Ambitious",
        "parts_intake_reduction": 0.55,
        "calibration_diag_reduction": 0.45,
        "fault_freq_reduction": 0.25,
        "dispatch_staging_reduction": 0.55,
    },
}


def ensure_directories() -> None:
    """Create all project output directories if missing."""
    for path in (
        DATA_RAW_DIR,
        DATA_EXTERNAL_DIR,
        DATA_PROCESSED_DIR,
        SQL_DIR,
        DASHBOARD_DIR,
        DASHBOARD_DATA_DIR,
        DASHBOARD_VENDOR_DIR,
        REPORTS_DIR,
        FIGURES_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
