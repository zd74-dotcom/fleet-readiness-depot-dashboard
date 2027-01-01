"""SQLite warehouse loader and SQL KPI view builder (simulated + real CA regulatory data)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict

import pandas as pd

from src.config import (
    CPUC_CSV_PATH,
    DATA_RAW_DIR,
    DMV_CSV_PATH,
    SQLITE_DB_PATH,
    SQL_VIEWS_PATH,
    ensure_directories,
)

KM_TO_MILES = 1.0 / 1.60934

TABLE_FILES = {
    "depots": "depots.csv",
    "vehicles": "vehicles.csv",
    "maintenance_work_orders": "maintenance_work_orders.csv",
    "vehicle_daily_status": "vehicle_daily_status.csv",
    "dispatch_logs": "dispatch_logs.csv",
}


def _load_cpuc_normalized_df(cpuc_csv_path: Path) -> pd.DataFrame:
    """Normalize OWID / CA CPUC monthly passenger-km CSV into clean SQLite columns."""
    raw = pd.read_csv(cpuc_csv_path)
    pkm_col = next(
        (c for c in raw.columns if "distance" in c.lower() or "passenger" in c.lower()),
        raw.columns[-1],
    )
    out = pd.DataFrame(
        {
            "entity": raw["Entity"].astype(str),
            "month_date": raw["Month"].astype(str),
            "year": raw["Month"].astype(str).str.slice(0, 4).astype(int),
            "passenger_km": pd.to_numeric(raw[pkm_col], errors="coerce").fillna(0.0).round(3),
        }
    )
    out["passenger_miles"] = (out["passenger_km"] * KM_TO_MILES).round(3)
    # Match OWID metadata note describing carrier mix across CPUC Deployment history
    out["carrier_mix_note"] = out["month_date"].apply(
        lambda m: "Waymo (drivered) + Cruise (limited driverless from Jun 2022)"
        if m < "2023-08"
        else (
            "Waymo + Cruise (unrestricted driverless commercial)"
            if m <= "2023-10"
            else "Waymo Deployment only (Cruise suspended Oct 2023; Zoox is Pilot)"
        )
    )
    return out.sort_values("month_date").reset_index(drop=True)


def build_sqlite_database(
    raw_dir: Path = DATA_RAW_DIR,
    db_path: Path = SQLITE_DB_PATH,
    views_sql_path: Path = SQL_VIEWS_PATH,
) -> Path:
    """Load all 5 simulated CSVs + 2 real CA regulatory CSVs into SQLite and apply SQL views."""
    ensure_directories()
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        for table_name, filename in TABLE_FILES.items():
            csv_path = raw_dir / filename
            if not csv_path.exists():
                raise FileNotFoundError(f"Missing expected CSV: {csv_path}")
            df = pd.read_csv(csv_path)
            df.to_sql(table_name, conn, if_exists="replace", index=False)

        # Load real external California regulatory tables
        if not DMV_CSV_PATH.exists():
            raise FileNotFoundError(f"Missing CA DMV CSV: {DMV_CSV_PATH}")
        pd.read_csv(DMV_CSV_PATH).to_sql("ca_dmv_annual_testing", conn, if_exists="replace", index=False)

        if not CPUC_CSV_PATH.exists():
            raise FileNotFoundError(f"Missing CA CPUC CSV: {CPUC_CSV_PATH}")
        _load_cpuc_normalized_df(CPUC_CSV_PATH).to_sql("ca_cpuc_monthly_pkm", conn, if_exists="replace", index=False)

        # Helpful operational & regulatory indexes
        index_statements = [
            "CREATE INDEX idx_v_depot ON vehicles (depot_id)",
            "CREATE INDEX idx_wo_depot_type ON maintenance_work_orders (depot_id, work_order_type)",
            "CREATE INDEX idx_wo_vehicle ON maintenance_work_orders (vehicle_id)",
            "CREATE INDEX idx_wo_date ON maintenance_work_orders (opened_date)",
            "CREATE INDEX idx_ds_depot_date ON vehicle_daily_status (depot_id, date)",
            "CREATE INDEX idx_ds_vehicle ON vehicle_daily_status (vehicle_id)",
            "CREATE INDEX idx_dsp_depot_date ON dispatch_logs (depot_id, date)",
            "CREATE INDEX idx_dsp_shift ON dispatch_logs (shift_name)",
            "CREATE INDEX idx_dmv_year_op ON ca_dmv_annual_testing (report_year, operator_short)",
            "CREATE INDEX idx_cpuc_month ON ca_cpuc_monthly_pkm (month_date)",
        ]
        for stmt in index_statements:
            conn.execute(stmt)

        views_sql = views_sql_path.read_text(encoding="utf-8")
        conn.executescript(views_sql)
        for view in ("v_release_conflicts", "v_status_conflicts"):
            conflict = conn.execute(f"SELECT dispatch_id FROM {view} LIMIT 1").fetchone()
            if conflict:
                raise ValueError(f"{view} failed for {conflict[0]}")
        conn.commit()
    finally:
        conn.close()

    print(f"[sqlite] Built warehouse and release, KPI and regulatory views at {db_path}")
    return db_path


def query_sql_views(db_path: Path = SQLITE_DB_PATH) -> Dict[str, pd.DataFrame]:
    """Query core SQL views back into DataFrames for reconciliation & reporting."""
    conn = sqlite3.connect(str(db_path))
    try:
        scorecard = pd.read_sql_query("SELECT * FROM v_depot_scorecard", conn)
        pareto = pd.read_sql_query("SELECT * FROM v_subsystem_downtime_pareto", conn)
        dmv = pd.read_sql_query("SELECT * FROM v_ca_dmv_zoox_vs_waymo", conn)
        cpuc = pd.read_sql_query("SELECT * FROM v_ca_cpuc_operator_summary", conn)
    finally:
        conn.close()
    return {"scorecard": scorecard, "pareto": pareto, "dmv": dmv, "cpuc": cpuc}


if __name__ == "__main__":
    build_sqlite_database()
