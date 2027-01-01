# Austin expansion checklist

The simulated site begins with 25 vehicles, seven bays, 12 chargers and 14 technicians on the roster. Only part of that equipment and staffing is assumed available concurrently to the replay queue. The [decision report](../reports/fleet_readiness_executive_report.md) contains the refreshed results and prices.

## Move from 25 to 35, then reassess before 50

- [ ] Operations analyst reconciles vehicle-days, maintenance intervals and dispatch statuses. Investigate any mismatch before review.
- [ ] Depot lead confirms **at least 88% readiness** over the last 30 days, measured against 24-hour vehicle time.
- [ ] Maintenance lead confirms **corrective MTTR at or below 4.5 h** for jobs opened in that window. Review the 90th percentile and repeat work separately.
- [ ] Dispatch lead confirms **at least 90% on time** across all assigned shifts, including missed slots. The ongoing network objective is 94%.
- [ ] Finance verifies monthly prices and the value of usable service hours. Inspect the least-cost option that passes all three criteria together in at least 27 of 30 paired replays at the proposed size. If none passes, hold and test a different intervention.
- [ ] The accountable manager documents the decision, unresolved risks and the next review date. Repeat a full 30-day review after a size change. A model result alone cannot authorize a real launch.

## Failure modes to review

Ratings below are workshop assumptions on 1–10 scales for severity, occurrence and difficulty of detection. Priority is their product. They are independent of the simulated performance measures. Missing approval or a departure during a hold stops the exercise regardless of rank.

| Failure mode | Effect | S | O | D | Priority | Owner and verification |
|---|---|---:|---:|---:|---:|---|
| Missing clearance | Invalid release record | 10 | 2 | 5 | 100 | Dispatch lead blocks the record and reviews event history |
| Parts stockout | Vehicle occupies a bay while waiting | 7 | 6 | 5 | 210 | Parts lead compares pick times and inventory cost with controls |
| Concurrent arrivals | Queue spills into the next shift | 7 | 6 | 4 | 168 | Maintenance lead tests dedicated bays with and without staffing |
| Unstaffed additional bay | Added cost without usable capacity | 6 | 5 | 4 | 120 | Site lead reconciles shift rosters with bay availability |
| Charger congestion | Missed pull-out despite clearance | 7 | 5 | 5 | 175 | Dispatcher measures charger occupancy separately from repairs |
| Repeat repair | Shorter first repair hides recurring work | 8 | 4 | 6 | 192 | Quality owner reviews repeats within seven days by vehicle and subsystem |
| Dropped assignment | On-time rate inflated | 6 | 4 | 5 | 120 | Analyst compares schedule IDs before and after dispatch |

## Pilot and review

At the current size, select a parts family before the trial. Compare similar jobs by severity, shift and week. Keep release requirements fixed. Review inventory cost per available service hour alongside actual demand, exception counts and repeat work each week. Pause for any clearance discrepancy or a deterioration in repeat faults. At day 30, re-evaluate all launch criteria. Staffing, bay and inventory changes remain hypotheses until tested.
