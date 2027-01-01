"""Release checks that require an actual pipeline run, including the warehouse."""
import json
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest

from src.config import DASHBOARD_JSON_PATH, ROOT_DIR, SQLITE_DB_PATH
from src.launch import _capacity_replay, checks, target_score
from src.simulate_fleet_data import _dispatch_result, _release_time


@pytest.fixture(scope="module")
def data():
    return json.loads(DASHBOARD_JSON_PATH.read_text())


def test_closed_open_intervals_and_original_schedule():
    assert _release_time(29, [(30, 40)]) == 29
    assert _release_time(30, [(30, 40), (40, 80)]) == 80
    assert _release_time(40, [(30, 40)]) == 40
    assert _dispatch_result(0, 30, [(30, 300)]) == (300, "On-Time", None)
    assert _dispatch_result(0, 30, [(30, 301)]) == (301, "Late", "Late Return from Maintenance")
    assert _dispatch_result(0, 30, [(30, 1800)])[:2] == (1800, "Late")
    assert _dispatch_result(0, 30, [(30, 1801)])[:2] == (None, "Missed")
    assert _dispatch_result(0, 30, [(400, 500)], retest_until=400)[:2] == (500, "Late")
    assert _dispatch_result(0, 30, [], cancelled=True)[:2] == (None, "Missed")


def test_all_assignments_and_release_invariants(data):
    assert SQLITE_DB_PATH.exists(), "Build the five raw tables and warehouse before testing."
    with sqlite3.connect(SQLITE_DB_PATH) as db:
        count, unique, departures, missed = db.execute(
            "SELECT count(*), count(distinct dispatch_id), count(actual_dispatch_at), "
            "sum(status='Missed') FROM dispatch_logs"
        ).fetchone()
        assert count == unique == data["meta"]["dispatch_log_count"] == departures + missed
        assert departures == data["release_audit"]["departures"]
        assert db.execute("SELECT COUNT(*) FROM v_release_conflicts").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM v_status_conflicts").fetchone()[0] == 0
        assert db.execute("""
            SELECT count(*) FROM dispatch_logs d JOIN vehicle_daily_status v USING(vehicle_id,date)
            WHERE v.pre_shift_ready = 0 AND d.shift_name LIKE 'Morning%'
              AND (d.retest_until IS NULL OR d.actual_dispatch_at < d.retest_until)
        """).fetchone()[0] == 0
        assert db.execute("""
            SELECT count(*) FROM dispatch_logs d
            WHERE d.delay_root_cause = 'Late Return from Maintenance'
              AND NOT EXISTS (SELECT 1 FROM maintenance_work_orders w
                  WHERE w.vehicle_id = d.vehicle_id AND w.cleared_at = d.available_at)
        """).fetchone()[0] == 0
        audit = pd.read_sql_query("SELECT * FROM v_depot_scorecard", db)
        assert len(audit) == 6


def test_austin_thresholds_and_paired_costs(data):
    launch = data["launch"]
    month = data["windows"]["last_30d"]["by_depot"]["AUS-01"]["kpis"]
    assert launch["gates"] == checks(month)
    assert (launch["decision"] == "Hold") == (not all(g["passes"] for g in checks(month)))
    exact = {"readiness_rate_pct": 88, "corrective_mttr_hrs": 4.5, "ontime_dispatch_pct": 90}
    assert all(g["passes"] for g in checks(exact))
    assert data["targets"]["ontime_dispatch_pct"] == 94
    for size in (25, 35, 50):
        rows = [r for r in launch["scenarios"] if r["vehicles"] == size]
        assert len(rows) == len(set(r["scenario"] for r in rows)) == 8
        assert len({r["scheduled"] for r in rows}) == 1
        for r in rows:
            assert 0 <= r["missed"] <= r["scheduled"]
            assert r["qualifies"] == (r["passing_seeds"] >= 0.9 * launch["seed_count"])
            assert 0 <= r["dispatch_p10"] <= r["dispatch_p90"] <= 100
            if r["recovered_hours"] > 0:
                assert abs(r["usd_per_hour"] * r["recovered_hours"] - r["monthly_usd"]) < 10
            else:
                assert r["usd_per_hour"] is None
        good = sorted((r["monthly_usd"], r["scenario"]) for r in rows if r["qualifies"])
        assert launch["least_cost"][str(size)] == (good[0][1] if good else None)


def test_small_queue_frees_technician_but_holds_bay():
    # Three simultaneous jobs, two bays. First two occupy them during parts waits.
    history = ([(21600, 1, 2, 1, True)], [(23000, 23000, 0, False)], 0)
    baseline = _capacity_replay([history] * 3, 0, 0, 0)
    with_parts = _capacity_replay([history] * 3, 0, 0, 1)
    with_bay = _capacity_replay([history] * 3, 0, 1, 0)
    assert baseline["missed"] == 3
    assert baseline["corrective_mttr_hrs"] == pytest.approx((4.25 + 4.25 + 8.25) / 3)
    assert with_parts["lost_hours"] < baseline["lost_hours"]
    assert with_bay["lost_hours"] < baseline["lost_hours"]


def test_one_snapshot_across_artifacts(data):
    for path in ("dashboard/data/dashboard_data.json", "dashboard/data/dashboard_data.js"):
        assert json.loads((ROOT_DIR / path).read_text().removeprefix(
            "window.FLEET_DASHBOARD_DATA = ").rstrip(";\n")) == data
    title = (ROOT_DIR / "README.md").read_text().split("<!-- results:start -->")[1].split(
        "<!-- results:end -->")[0].strip()
    report = (ROOT_DIR / "reports/fleet_readiness_executive_report.md").read_text()
    assert title in report and data["meta"]["snapshot"] in report
    with ZipFile(ROOT_DIR / "deliverables/Depot_Readiness_Scorecard_and_Model.xlsx") as book:
        assert book.testzip() is None
        def cells(sheet):
            return {c.attrib["r"]: c for c in ET.fromstring(book.read(
                f"xl/worksheets/sheet{sheet}.xml")).iterfind(".//{*}c")}
        score = cells(1)
        assert data["meta"]["snapshot"] in "".join(score["A2"].itertext())
        for i, d in enumerate(data["windows"]["full_180d"]["depot_scorecard"], 10):
            assert target_score(d) == d["target_score"]
            assert float(score[f"M{i}"].findtext("{*}v")) == pytest.approx(d["target_score"])
        model = cells(2)
        for cell, metric, factor in [("B13", "readiness_new_pct", 100),
                                     ("E13", "mttr_new_hrs", 1), ("G13", "ontime_new_pct", 100)]:
            assert model[cell].find("{*}f") is not None
            assert float(model[cell].findtext("{*}v")) * factor == pytest.approx(
                data["simulator"]["scenarios_network"]["base"][metric], abs=.0051)
