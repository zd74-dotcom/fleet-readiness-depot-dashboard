"""Discover six consecutive Waymo California driverless deployment filings."""
import calendar
import csv
from datetime import date, datetime
from decimal import Decimal
from html.parser import HTMLParser
import io
from pathlib import PurePosixPath
import re
from urllib.parse import urljoin
from zipfile import ZipFile

INDEX = ("https://www.cpuc.ca.gov/regulatory-services/licensing/"
         "transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting")
PREFIX = ("https://www.cpuc.ca.gov/-/media/cpuc-website/divisions/"
          "consumer-protection-and-enforcement-division/documents/tlab/av-programs/")
ARCHIVE = re.compile(re.escape(PREFIX) + r"waymo-deployment-(20\d\d)q([1-4])\.zip")
MEMBER = re.compile(r"PSG0038152_\d{4}_\d{2}_AV_ *Month[_-](?:Level(?:_Part0)?|Part0)-Deployment\.csv")
METRICS = ("p1", "p2", "p3", "zev", "passenger")


def allowed(url):
    return url == INDEX or bool(ARCHIVE.fullmatch(url))


class Filings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            url = urljoin(INDEX, dict(attrs).get("href") or "")
            match = ARCHIVE.fullmatch(url)
            if match:
                year, quarter = map(int, match.groups())
                self.links[4 * year + quarter - 1] = url
            elif "waymo-deployment-" in url.lower() and ".zip" in url.lower():
                raise ValueError(f"Review changed CPUC link format {url}")


def discover(raw):
    parser = Filings()
    parser.feed(raw.decode("utf-8-sig"))
    latest = max(parser.links)
    periods = range(latest - 5, latest + 1)
    if any(k not in parser.links for k in periods):
        raise ValueError("Incomplete six-quarter filing history")
    return [parser.links[k] for k in periods]


def numeric(value, scale=1):
    if not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?", value):
        raise ValueError("Missing, redacted or invalid measurement")
    x = Decimal(value.replace(",", "")) * scale
    if x != x.to_integral_value():
        raise ValueError("Expected a whole count")
    return int(x)


def months(raw):
    # Read only the small driverless summary in memory, never extract a ZIP.
    with ZipFile(io.BytesIO(raw)) as archive:
        candidates = [item for item in archive.infolist()
                      if MEMBER.fullmatch(PurePosixPath(item.filename).name)
                      and "driverless" in item.filename.lower()]
        if len(candidates) != 1 or candidates[0].file_size > 64_000:
            raise ValueError("Expected one small driverless month table")
        content = archive.read(candidates[0]).decode("utf-8-sig")
    result = []
    for r in csv.DictReader(io.StringIO(content)):
        if r["TCPID"] != "PSG0038152":
            raise ValueError("Unexpected operator ID")
        key = date(int(r["Year"]), int(r["Month"]), 1).strftime("%Y-%m")
        values = [numeric(r["TotalVMTPeriod" + str(i)], 100) for i in (1, 2, 3)]
        values += [numeric(r[k], 100) for k in ("TotalVMTZEV", "TotalPMT")]
        result.append(dict(key=key, trips=numeric(r["TotalTrips"]), **dict(zip(METRICS, values))))
    if len(result) != 3:
        raise ValueError("Expected three monthly summaries per filing")
    return sorted(result, key=lambda r: r["key"])


def collect(get):
    return [row for url in discover(get(INDEX)) for row in months(get(url))]


def validate(rows, stamp, urls):
    if len(rows) != 18 or len(urls) != 7 or urls[0] != INDEX:
        raise ValueError("Expected six filings covering 18 months")
    prior = None
    for i, row in enumerate(rows):
        if set(row) != {"key", "trips", *METRICS}:
            raise ValueError("Unexpected deployment fields")
        first = datetime.strptime(row["key"], "%Y-%m")
        year, month = first.year, first.month
        last_day = calendar.monthrange(year, month)[1]
        serial = year * 12 + month
        archive = f"{PREFIX}waymo-deployment-{year}q{(month - 1) // 3 + 1}.zip"
        if ((prior is not None and serial != prior + 1) or date(year, month, last_day) > stamp
                or urls[i // 3 + 1] != archive or row["key"] != first.strftime("%Y-%m")):
            raise ValueError("Duplicate, out-of-order, future or mismatched filing month")
        prior = serial
        if (any(type(row[k]) is not int or row[k] < 0 for k in (*METRICS, "trips"))
                or not row["trips"] or not row["zev"] or not row["p3"]):
            raise ValueError("Invalid monthly counts or distances")
        # This operator's reported ZEV miles cover all three periods. Allow rounding.
        if abs(row["p1"] + row["p2"] + row["p3"] - row["zev"]) > 2:
            raise ValueError("Review distance coverage before using a changed ZEV fleet mix")


def check_progress(old, new):
    if new[-1]["key"] < old[-1]["key"]:
        raise ValueError("Quarterly reporting regressed")
