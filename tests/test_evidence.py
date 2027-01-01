"""Regression tests for evidence integrity. No live network access."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from research import archive, source


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = archive.read_history()
        cls.entry = cls.history[-1]
        cls.rows = cls.entry["rows"]
        cls.latest = archive.SNAPSHOTS / cls.entry["name"]
        cls.urls = [s["url"] for s in json.loads(cls.latest.read_bytes())["sources"]]

    def validate(self, rows):
        source.validate(rows, self.entry["date"], self.urls)

    def test_incomplete_windows_and_duplicate_keys_fail(self):
        self.validate(self.rows)
        with self.assertRaises(ValueError):
            self.validate(self.rows[:-1])
        with self.assertRaises(ValueError):
            self.validate([self.rows[0], *self.rows[:-1]])

    def test_raw_content_cannot_be_silently_rewritten(self):
        with TemporaryDirectory() as tmp:
            first = archive.SNAPSHOTS / self.history[0]["name"]
            (Path(tmp) / first.name).write_bytes(first.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "changed snapshot"):
                archive.read_history(Path(tmp))

    def test_duplicate_refresh_makes_no_new_snapshot(self):
        def collect(get):
            for url in self.urls:
                get(url)
            return self.rows
        with patch.object(source, "collect", collect):
            self.assertIsNone(archive.acquire(self.history, lambda url: b"fixture"))

    def test_revisions_and_retirements_count_once(self):
        common = dict(self.entry, rows=[{"key": "a"}, {"key": "b"}])
        next_entry = dict(common, rows=[{"key": "a", "value": 3}, {"key": "c"}])
        c = archive.changes([common, next_entry])
        self.assertEqual((c["added"], c["left_window"], c["revised"], c["overlap"]), (1, 1, 1, 1))

    def test_future_data_and_unapproved_sources_fail_closed(self):
        with self.assertRaises(ValueError):
            source.validate(self.rows, date(2000, 1, 1), self.urls)
        with self.assertRaises(ValueError):
            archive.download("https://example.org/other-data")

    def test_only_load_driverless_totals_and_check_rounding(self):
        import io
        from zipfile import ZipFile
        csv = "TCPID,Year,Month,TotalTrips,TotalVMTPeriod1,TotalVMTPeriod2,TotalVMTPeriod3,TotalVMTZEV,TotalPMT\n"
        csv += "".join(f'PSG0038152,2025,{i},"1,500",1.00,2.00,3.00,6.00,7.00\n' for i in (4, 5, 6))
        for suffix in (" Month_Level", "Month-Level_Part0", "Month_Part0"):
            buf = io.BytesIO()
            with ZipFile(buf, "w") as z:
                filename = f"PSG0038152_2025_08_AV_{suffix}-Deployment.csv"
                z.writestr("Drivered/" + filename, "ignore")
                z.writestr("Driverless/" + filename, csv)
            first = source.months(buf.getvalue())[0]
            self.assertEqual((first["trips"], first["passenger"]), (1500, 700))
        bad = deepcopy(self.rows)
        bad[0]["zev"] += 10
        with self.assertRaises(ValueError):
            self.validate(bad)
        with self.assertRaises(ValueError):
            source.numeric("REDACTED")

    def test_discovery_requires_contiguous_official_releases(self):
        links = [f'<a href="{url}">Waymo</a>' for url in self.urls[1:]]
        self.assertEqual(source.discover("".join(reversed(links)).encode()), self.urls[1:])
        with self.assertRaises(ValueError):
            source.discover("".join(links[1:]).encode())
