# How much mileage does a trip forecast miss?

**Test more frequent mileage updates alongside the current plan.** In 2026 Q3, daily trips fell 4.3% and daily vehicle miles rose 17.0% versus 2026 Q2. Using the prior quarter’s mileage per trip, the plan was 6.07 million miles short with actual trips and 7.25 million miles short with estimated trips. These are public California driverless deployment figures for Waymo. The [Austin launch decision](../reports/fleet_readiness_executive_report.md) uses a separate simulation.

## What changed?

| Quarter | Trips/day | Vehicle mi/day | Vehicle mi/trip | Without passenger | Passenger mi/vehicle mi |
|---|---:|---:|---:|---:|---:|
| 2025 Q2 | 24,559 | 150,415 | 6.12 | 44.9% | 0.75 |
| 2025 Q3 | 29,087 | 184,949 | 6.36 | 43.8% | 0.76 |
| 2025 Q4 | 40,745 | 268,872 | 6.60 | 43.8% | 0.70 |
| 2026 Q1 | 43,399 | 293,217 | 6.76 | 43.1% | 0.69 |
| 2026 Q2 | 46,374 | 309,267 | 6.67 | 41.1% | 0.90 |
| 2026 Q3 | 44,384 | 361,969 | 8.16 | 47.9% | 0.81 |

Daily normalization accounts for different quarter lengths. Each miles-per-trip value divides total vehicle miles by all reported trips. The share without a passenger includes miles between assignments and travel to pickup. It can include necessary repositioning.

From 2026 Q2 to 2026 Q3, changes in trip volume at the prior mileage rate account for **-13,277 miles/day**. The new distance per trip at current volume accounts for **+65,980 miles/day**. These two contributions sum to the observed daily change before rounding. The share without passengers changed by +6.8 percentage points. Versus 2025 Q3 a year earlier, daily trips changed +52.6% and daily mileage changed +95.7%.

## Backtest with the trip count known

Each row holds the prior quarter’s vehicle miles per trip fixed, then applies it to actual trips. Positive errors indicate an underestimate. “Versus actual” divides the gap by actual miles. “Versus plan” divides the same gap by planned miles, the buffer a planner would have needed in hindsight.

| Quarter tested | Plan (million mi) | Actual − plan (million mi) | Versus actual | Versus plan |
|---|---:|---:|---:|---:|
| 2025 Q3 | 16.39 | +0.63 | +3.7% | +3.8% |
| 2025 Q4 | 23.84 | +0.90 | +3.6% | +3.8% |
| 2026 Q1 | 25.77 | +0.61 | +2.3% | +2.4% |
| 2026 Q2 | 28.51 | -0.37 | -1.3% | -1.3% |
| 2026 Q3 | 27.23 | +6.07 | +18.2% | +22.3% |

## Does updating the rate help?

For each month, I compared the frozen prior-quarter rate with a one-month lag using the same realized trips. Weighted absolute percentage error is total absolute monthly mileage error divided by total observed miles. The final quarter is shown separately so a large miss cannot conceal earlier performance.

| Evaluation period | Prior quarter | Prior month |
|---|---:|---:|
| All 15 months | 6.62% | 2.83% |
| First 12 months | 2.61% | 1.23% |
| Final 3 months | 18.23% | 7.47% |

## What if next month’s trip count is unknown?

I projected trips as the previous month’s daily average times the days in the upcoming month. Both mileage rules receive this same trip estimate. All inputs precede the month being tested. The forecast assumes a local planner can access the prior month’s figures immediately. CPUC publishes quarterly.

| Evaluation period | Prior quarter | Prior month |
|---|---:|---:|
| All 15 months | 11.77% | 8.55% |
| First 12 months | 8.31% | 7.21% |
| Final 3 months | 21.76% | 12.44% |

The quarterly rule understated mileage in **13 of 15 months**. The monthly rule understated it in **11 of 15**, with a worst shortfall of **24.4%** of actual miles. The monthly rule left 10.40 million uncovered miles summed over short months. Extra capacity in other months cannot cover those shortfalls.

The proposed test requires lower error in both time blocks under both trip assumptions and no increase in the number of underestimated months with projected trips. Five quarter transitions cannot identify the effects of service area, route mix or fleet size. Size any contingency with local data before acting.

## Local test before changing resources

1. **Depot planner.** Log daily odometer totals, dispatched trips and work-order hours by depot for 12 weeks. Reconcile missing readings before evaluating either rule. Keep existing staffing, maintenance and launch criteria in place.
2. **Operations analyst.** Freeze a start-of-trial mileage-per-trip estimate and compare it against a trailing 28-day estimate updated weekly. Use the same planned trips for both. Separately repeat with actual trips to isolate mileage error.
3. **Decision.** Require at least 95% odometer coverage and at least a 10% relative reduction in absolute mileage error, with no increase in weeks that understate maintenance demand, before testing a staffing change. These are proposed pilot thresholds. A mileage improvement alone cannot establish repair hours, safety or release readiness.

## Source and units

[CPUC quarterly filings](https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting) · [Reporting dictionary](https://www.cpuc.ca.gov/-/media/cpuc-website/divisions/consumer-protection-and-enforcement-division/documents/tlab/av-programs/cpuc-av-deployment-data-template-and-dictionary-av-pd---v2.xlsx) · [Vehicle-mile period definitions](https://docs.cpuc.ca.gov/PublishedDocs/Efile/G000/M350/K324/350324330.PDF#page=18)

The snapshot holds 2025-04 to 2026-09 monthly driverless summaries. Trips are whole counts. Distances are stored as hundredths of a mile. Vehicle miles sum periods 1, 2 and 3. ZEV miles are a cross-check within 0.02 mile per month for this operator, never an additional period. Passenger miles count distance traveled by riders. The analysis uses no redacted trip, incident or charging records.

## Evidence and version history

This snapshot is the baseline for the next review.

[Source snapshot](snapshots/00001-2027-01-01-d7387445e05d.json) · [Calculated results](results.json) · [Interactive analysis](https://zd74-dotcom.github.io/fleet-readiness-depot-dashboard/dashboard/research.html) · [Refresh protocol](README.md)

Retrieved 2027-01-01 UTC. Snapshot 1 has 18 new keys, 0 revisions and 0 keys outside the current window. Each run analyzes the latest validated window once.
