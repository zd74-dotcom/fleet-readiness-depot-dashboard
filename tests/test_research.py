"""Published research must replay exactly with no network access."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from research import archive, source, study
from research.__main__ import guard_branch, run


class ResearchTests(unittest.TestCase):
    def test_published_artifacts_match_the_snapshot(self):
        with patch.object(archive, "download", side_effect=AssertionError("Offline only")):
            run("check")

    def test_refresh_requires_a_feature_branch(self):
        for name in ("main", "master", "gh-pages", ""):
            with patch("subprocess.check_output", return_value=name):
                with self.assertRaises(ValueError):
                    guard_branch()
        with patch("subprocess.check_output", side_effect=["research/test", " M README.md"]):
            with self.assertRaises(ValueError):
                guard_branch()

    def test_second_vintage_preserves_parent_and_detects_revision(self):
        first = archive.read_history()[0]
        r = json.loads((archive.SNAPSHOTS / first["name"]).read_bytes())
        rows = r["observations"]
        rows[0]["trips"] += 1

        def fake_collect(get):
            for item in r["sources"]:
                get(item["url"])
            return rows

        with patch.object(source, "collect", fake_collect):
            entry, raw = archive.acquire([first], fetch=lambda url: b"new feed")
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            (tmp / first["name"]).write_bytes((archive.SNAPSHOTS / first["name"]).read_bytes())
            (tmp / entry["name"]).write_bytes(raw)
            chain = archive.read_history(tmp)
            self.assertEqual(len(chain), 2)
            self.assertEqual(archive.changes(chain)["revised"], 1)
            self.assertEqual(json.loads(raw)["parent_sha256"], first["sha256"])
            self.assertEqual(archive.changes(chain)["added"], 0)
            self.assertTrue(study.change(first["rows"], chain[-1]["rows"]))

    def test_use_weighted_rates_and_correct_day_counts(self):
        rows = [dict(key="2024-01",trips=1,p1=100,p2=100,p3=200,passenger=300),
                dict(key="2024-02",trips=3,p1=100,p2=200,p3=900,passenger=1000)]
        q = study.aggregate(rows)
        self.assertEqual((q["trips"],q["days"],q["miles"],q["miles_trip"]), (4,60,16,4))
        self.assertEqual(q["empty_pct"],31.25)

    def test_trip_forecast_cannot_see_current_month_mileage(self):
        rows = [r.copy() for r in archive.read_history()[-1]["rows"]]
        old = study.backtest(rows)
        rows[4]["p1"] += 1_000_000
        new = study.backtest(rows)
        self.assertNotEqual(old[1]["actual"],new[1]["actual"])
        for metric in ("quarter","month_lag"):
            self.assertEqual(old[1][metric],new[1][metric])
        self.assertNotEqual(old[2]["month_lag"],new[2]["month_lag"])
        self.assertEqual(old[2]["quarter"],new[2]["quarter"])

    def test_decomposition_and_denominators(self):
        r = study.analyze(archive.read_history()[-1]["rows"])
        self.assertEqual(len(r["months"]),15)
        for a,b,c in zip(r["quarters"],r["quarters"][1:],r["comparisons"]):
            self.assertAlmostEqual(c["volume_miles_day"] + c["intensity_miles_day"],
                                   b["daily_miles"] - a["daily_miles"])
            self.assertAlmostEqual(c["miss_pct_actual"],100*c["miss_miles"]/b["miles"])
            self.assertAlmostEqual(c["change_pct_plan"],100*c["miss_miles"]/c["expected_miles"])
        self.assertEqual(r["year_over_year"]["from"], r["quarters"][1]["period"])

    def test_wape_uses_absolute_errors_before_aggregating(self):
        errors = [{"actual":10, "plan":15}, {"actual":90,"plan":85}]
        self.assertEqual(study.wape(errors,"plan"),10)

    def test_plans_never_consume_current_trip_volume(self):
        rows = [row.copy() for row in archive.read_history()[-1]["rows"]]
        before = study.backtest(rows)
        rows[7]["trips"] *= 2
        rows[7]["p2"] += 100000
        after = study.backtest(rows)
        for key in ("planned_trips","plan_quarter","plan_month_lag"):
            self.assertEqual(before[4][key],after[4][key])
        self.assertNotEqual(before[4]["quarter"],after[4]["quarter"])
        self.assertNotEqual(before[5]["planned_trips"],after[5]["planned_trips"])

    def test_forecast_month_length_and_nonoffsetting_shortfalls(self):
        rows = [dict(key=f"2024-{m:02d}",trips=310,p1=300,p2=200,p3=1500,passenger=1800)
                for m in (1,2,3,4)]
        [april] = study.backtest(rows)
        self.assertEqual(april["planned_trips"],300)
        risk = study.shortages([dict(actual=10,plan=12),dict(actual=10,plan=8)],"plan")
        self.assertEqual((risk["missing_miles"], risk["under_months"],risk["worst_pct"]), (2,1,20))

    def test_rolling_assumptions_are_separate_from_realized_trips(self):
        report = study.analyze(archive.read_history()[0]["rows"])
        self.assertAlmostEqual(report["planned_wape"]["all"]["month_lag"],8.55408,places=4)
        self.assertEqual(report["risk"]["month_lag"]["under_months"],11)
        self.assertEqual(report["risk"]["quarter"]["under_months"],13)
        # Score an archived Q2 boundary against Q3, preserving the actual time order.
        rows = archive.read_history()[0]["rows"]
        baseline = [dict(x,key=f"2025-0{j}") for j,x in enumerate(rows[:3],1)] + rows[:-3]
        self.assertIn("2026 Q3",study.change(baseline,rows))
