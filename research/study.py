"""Rolling-origin distance backtest, conditional on realized trip counts."""
import calendar
from datetime import date


def aggregate(rows):
    days = sum(calendar.monthrange(*map(int, row["key"].split("-")))[1] for row in rows)
    trips = sum(r["trips"] for r in rows)
    p1, p2, p3, passenger = (sum(r[key] for r in rows) / 100
                             for key in ("p1", "p2", "p3", "passenger"))
    miles = p1 + p2 + p3
    first = date.fromisoformat(rows[0]["key"] + "-01")
    return {
        "period": f"{first.year} Q{(first.month - 1) // 3 + 1}", "days": days,
        "trips": trips, "miles": miles, "miles_trip": miles / trips,
        "daily_trips": trips / days, "daily_miles": miles / days,
        "p1": p1, "p2": p2, "p3": p3,
        "empty_pct": 100 * (p1 + p2) / miles, "passenger_miles_per_vehicle_mile": passenger / miles,
    }


def compare(before, after):
    expected = after["trips"] * before["miles_trip"]
    volume = (after["daily_trips"] - before["daily_trips"]) * before["miles_trip"]
    intensity = after["daily_trips"] * (after["miles_trip"] - before["miles_trip"])
    return {
        "from": before["period"], "to": after["period"],
        "trip_change_pct": 100 * (after["daily_trips"] / before["daily_trips"] - 1),
        "mileage_change_pct": 100 * (after["daily_miles"] / before["daily_miles"] - 1),
        "empty_change_pp": after["empty_pct"] - before["empty_pct"],
        "expected_miles": expected, "miss_miles": after["miles"] - expected,
        "miss_pct_actual": 100 * (1 - expected / after["miles"]),
        "change_pct_plan": 100 * (after["miles"] / expected - 1),
        "volume_miles_day": volume, "intensity_miles_day": intensity,
        "p1_miles_day": after["p1"] / after["days"] - before["p1"] / before["days"],
    }


def backtest(rows):
    """The two rules use only ratios from fully preceding observation periods."""
    out = []
    for j in range(3, len(rows)):
        current = aggregate([rows[j]])
        start = j - j % 3
        last_quarter = aggregate(rows[start - 3:start])
        last_month = aggregate([rows[j - 1]])
        predicted_trips = last_month["daily_trips"] * current["days"]
        out.append({"month": rows[j]["key"], "actual": current["miles"],
                    "observed_trips": current["trips"], "planned_trips": predicted_trips,
                    "plan_quarter": last_quarter["miles_trip"] * predicted_trips,
                    "plan_month_lag": last_month["miles_trip"] * predicted_trips,
                    "quarter": last_quarter["miles_trip"] * current["trips"],
                    "month_lag": last_month["miles_trip"] * current["trips"]})
    return out


def wape(entries, rule):
    return 100 * sum(abs(x["actual"] - x[rule]) for x in entries) / sum(x["actual"] for x in entries)


def evaluate(months, prefix=""):
    groups = {"all": months, "prior": months[:-3], "latest": months[-3:]}
    return {name: {rule: wape(segment, prefix + rule) for rule in ("quarter", "month_lag")}
            for name, segment in groups.items()}


def shortages(months, rule):
    gaps = [r["actual"] - r[rule] for r in months]
    return dict(under_months=sum(gap > 0 for gap in gaps),
                missing_miles=sum(max(gap, 0) for gap in gaps),
                worst_pct=max(0, max(100 * g / r["actual"] for g, r in zip(gaps, months))))


def analyze(rows):
    q = [aggregate(rows[j:j + 3]) for j in range(0, len(rows), 3)]
    comparisons = [compare(a, b) for a, b in zip(q, q[1:])]
    months = backtest(rows)
    last = comparisons[-1]
    errors = evaluate(months)
    planned = evaluate(months, "plan_")
    risk = {k: shortages(months, "plan_" + k) for k in ("quarter", "month_lag")}
    better = (all(x["month_lag"] < x["quarter"] for e in (errors, planned) for x in e.values())
              and risk["month_lag"]["under_months"] <= risk["quarter"]["under_months"])
    decision = ("Test more frequent mileage updates alongside the current plan." if better
                else "Track mileage alongside trips. Keep both planning rules in the trial.")
    def gap_label(value):
        if abs(value) < 5000:
            return "within 5,000 miles of actual mileage"
        return f"{abs(value) / 1e6:.2f} million miles {'short' if value > 0 else 'over'}"

    projected_gap = sum(m["actual"] - m["plan_quarter"] for m in months[-3:])

    def direction(change):
        return (f"rose {change:.1f}%" if change > 0 else
                f"fell {abs(change):.1f}%" if change < 0 else "held steady")

    return {
        "from": rows[0]["key"], "through": rows[-1]["key"], "quarters": q,
        "comparisons": comparisons, "year_over_year": compare(q[-5], q[-1]),
        "months": months, "wape": errors, "planned_wape": planned, "risk": risk,
        "decision": decision,
        "headline": (f"In {last['to']}, daily trips {direction(last['trip_change_pct'])} "
                     f"and daily vehicle miles {direction(last['mileage_change_pct'])} versus {last['from']}. "
                     f"Using the prior quarter’s mileage per trip, the plan was "
                     f"{gap_label(last['miss_miles'])} with actual trips and "
                     f"{gap_label(projected_gap)} with estimated trips."),
    }


def change(before, after):
    """Score the first new quarter with the actual rate known at the prior review."""
    old = analyze(before)
    fresh = [row for row in after if row["key"] > before[-1]["key"]]
    if not fresh:
        return "Revised filing within the existing window. No new quarter available for scoring."
    year, month = map(int, before[-1]["key"].split("-"))
    if fresh[0]["key"] != f"{year + month // 12}-{month % 12 + 1:02d}":
        return "A quarter is missing since the last review. Hold prospective scoring until reconciled."
    check = compare(old["quarters"][-1], aggregate(fresh[:3]))
    test = backtest(before[-3:] + fresh[:3])
    return (f"Using the archived {check['from']} ratio, the {check['to']} mileage gap was "
            f"{check['miss_miles']:+,.0f} miles. Monthly weighted absolute error was "
            f"{wape(test, 'quarter'):.2f}% at the frozen rate and {wape(test, 'month_lag'):.2f}% "
            f"using the preceding month. With trips estimated in advance, those errors were "
            f"{wape(test, 'plan_quarter'):.2f}% and {wape(test, 'plan_month_lag'):.2f}%. "
            f"The first input rate stays frozen at its previously reported value.")
