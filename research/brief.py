"""Generate a decision memo while keeping the CPUC evidence distinct from Austin."""


def compose(r):
    a, b = r["quarters"][-2:]
    x = r["comparisons"][-1]
    y = r["year_over_year"]
    metrics = "\n".join(
        f"| {q['period']} | {q['daily_trips']:,.0f} | {q['daily_miles']:,.0f} | "
        f"{q['miles_trip']:.2f} | {q['empty_pct']:.1f}% | {q['passenger_miles_per_vehicle_mile']:.2f} |"
        for q in r["quarters"])
    checks = "\n".join(
        f"| {t['to']} | {t['expected_miles']/1e6:.2f} | {t['miss_miles']/1e6:+.2f} | "
        f"{t['miss_pct_actual']:+.1f}% | {t['change_pct_plan']:+.1f}% |"
        for t in r["comparisons"])
    errors = "\n".join(
        f"| {name} | {r['wape'][k]['quarter']:.2f}% | {r['wape'][k]['month_lag']:.2f}% |"
        for k, name in (("all", "All 15 months"), ("prior", "First 12 months"), ("latest", "Final 3 months")))
    return f"""# How much mileage does a trip forecast miss?

**{r['decision']}** {r['headline']} These are public California driverless deployment figures for Waymo. The [Austin launch decision](../reports/fleet_readiness_executive_report.md) uses a separate simulation.

## What changed?

| Quarter | Trips/day | Vehicle mi/day | Vehicle mi/trip | Without passenger | Passenger mi/vehicle mi |
|---|---:|---:|---:|---:|---:|
{metrics}

Daily normalization accounts for different quarter lengths. Each miles-per-trip value divides total vehicle miles by all reported trips. The share without a passenger includes miles between assignments and travel to pickup. It can include necessary repositioning.

From {a['period']} to {b['period']}, changes in trip volume at the prior mileage rate account for **{x['volume_miles_day']:+,.0f} miles/day**. The new distance per trip at current volume accounts for **{x['intensity_miles_day']:+,.0f} miles/day**. These two contributions sum to the observed daily change before rounding. The share without passengers changed by {x['empty_change_pp']:+.1f} percentage points. Versus {y['from']} a year earlier, daily trips changed {y['trip_change_pct']:+.1f}% and daily mileage changed {y['mileage_change_pct']:+.1f}%.

## Backtest with the trip count known

Each row holds the prior quarter’s vehicle miles per trip fixed, then applies it to actual trips. Positive errors indicate an underestimate. “Versus actual” divides the gap by actual miles. “Versus plan” divides the same gap by planned miles, the buffer a planner would have needed in hindsight.

| Quarter tested | Plan (million mi) | Actual − plan (million mi) | Versus actual | Versus plan |
|---|---:|---:|---:|---:|
{checks}

## Does updating the rate help?

For each month, I compared the frozen prior-quarter rate with a one-month lag using the same realized trips. Weighted absolute percentage error is total absolute monthly mileage error divided by total observed miles. The final quarter is shown separately so a large miss cannot conceal earlier performance.

| Evaluation period | Prior quarter | Prior month |
|---|---:|---:|
{errors}

The recommendation favors testing monthly updates only when that rule lowers error in both time blocks. This is a retrospective comparison with five quarter transitions. CPUC publishes quarterly, so a month-by-month policy would need timely local odometer data. Actual trips are known in this test. Real forecasts also have trip-count error. Service area, route mix and fleet size may change over time.

## Local test before changing resources

1. **Depot planner.** Log daily odometer totals, dispatched trips and work-order hours by depot for 12 weeks. Reconcile missing readings before evaluating either rule. Keep existing staffing, maintenance and launch criteria in place.
2. **Operations analyst.** Freeze a start-of-trial mileage-per-trip estimate and compare it against a trailing 28-day estimate updated weekly. Use the same planned trips for both. Separately repeat with actual trips to isolate mileage error.
3. **Decision.** Require at least 95% odometer coverage and at least a 10% relative reduction in absolute mileage error, with no increase in weeks that understate maintenance demand, before testing a staffing change. These are proposed pilot thresholds. A mileage improvement alone cannot establish repair hours, safety or release readiness.

## Source and units

[CPUC quarterly filings](https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting) · [Reporting dictionary](https://www.cpuc.ca.gov/-/media/cpuc-website/divisions/consumer-protection-and-enforcement-division/documents/tlab/av-programs/cpuc-av-deployment-data-template-and-dictionary-av-pd---v2.xlsx) · [Vehicle-mile period definitions](https://docs.cpuc.ca.gov/PublishedDocs/Efile/G000/M350/K324/350324330.PDF#page=18)

The snapshot holds {r['from']} to {r['through']} monthly driverless summaries. Trips are whole counts. Distances are stored as hundredths of a mile. Vehicle miles sum periods 1, 2 and 3. ZEV miles are a cross-check within 0.02 mile per month for this operator, never an additional period. Passenger miles count distance traveled by riders. The analysis uses no redacted trip, incident or charging records."""
