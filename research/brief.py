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
    plan = r["planned_wape"]
    risk = r["risk"]
    planned_rows = "\n".join(
        f"| {name} | {plan[k]['quarter']:.2f}% | {plan[k]['month_lag']:.2f}% |"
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

## What if next month’s trip count is unknown?

I projected trips as the previous month’s daily average times the days in the upcoming month. Both mileage rules receive this same trip estimate. All inputs precede the month being tested. The forecast assumes a local planner can access the prior month’s figures immediately. CPUC publishes quarterly.

| Evaluation period | Prior quarter | Prior month |
|---|---:|---:|
{planned_rows}

The quarterly rule understated mileage in **{risk['quarter']['under_months']} of 15 months**. The monthly rule understated it in **{risk['month_lag']['under_months']} of 15**, with a worst shortfall of **{risk['month_lag']['worst_pct']:.1f}%** of actual miles. The monthly rule left {risk['month_lag']['missing_miles']/1e6:.2f} million uncovered miles summed over short months. Extra capacity in other months cannot cover those shortfalls.

The proposed test requires lower error in both time blocks under both trip assumptions and no increase in the number of underestimated months with projected trips. Five quarter transitions cannot identify the effects of service area, route mix or fleet size. Size any contingency with local data before acting.

## Local test before changing resources

1. **Depot planner.** Log daily odometer totals, dispatched trips and work-order hours by depot for 12 weeks. Reconcile missing readings before evaluating either rule. Keep existing staffing, maintenance and launch criteria in place.
2. **Operations analyst.** Freeze a start-of-trial mileage-per-trip estimate and compare it against a trailing 28-day estimate updated weekly. Use the same planned trips for both. Separately repeat with actual trips to isolate mileage error.
3. **Decision.** Require at least 95% odometer coverage and at least a 10% relative reduction in absolute mileage error, with no increase in weeks that understate maintenance demand, before testing a staffing change. These are proposed pilot thresholds. A mileage improvement alone cannot establish repair hours, safety or release readiness.

## Source and units

[CPUC quarterly filings](https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting) · [Reporting dictionary](https://www.cpuc.ca.gov/-/media/cpuc-website/divisions/consumer-protection-and-enforcement-division/documents/tlab/av-programs/cpuc-av-deployment-data-template-and-dictionary-av-pd---v2.xlsx) · [Vehicle-mile period definitions](https://docs.cpuc.ca.gov/PublishedDocs/Efile/G000/M350/K324/350324330.PDF#page=18)

The snapshot holds {r['from']} to {r['through']} monthly driverless summaries. Trips are whole counts. Distances are stored as hundredths of a mile. Vehicle miles sum periods 1, 2 and 3. ZEV miles are a cross-check within 0.02 mile per month for this operator, never an additional period. Passenger miles count distance traveled by riders. The analysis uses no redacted trip, incident or charging records."""
