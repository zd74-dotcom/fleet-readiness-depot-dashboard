# Austin expansion decision

**Hold Austin at 25 vehicles.** I modeled 200 vehicles across 6 simulated depots. Austin met 1 of 3 launch criteria over the last 30 days. Readiness was **89.06%** against an 88% minimum, mean corrective repair time was **5.005 hours** against a 4.5-hour maximum and on-time dispatch was **84.11%** against a 90% minimum.

**Analysis period** · 2026-10-29 to 2026-11-27 · 87 corrective jobs · 2,454 assigned shifts

| Launch criterion | Austin | Threshold | Result |
|---|---:|---:|---|
| Readiness | 89.06% | >= 88.0% | Meets |
| Corrective MTTR | 5.005h | <= 4.5h | Misses |
| On-time dispatch | 84.11% | >= 90.0% | Misses |

Readiness measures the fraction of 24-hour vehicle time available for service. Repair time includes queueing through clearance on corrective jobs opened in the window. Dispatch includes missed shifts in the denominator. The network team uses a 94% on-time target. Austin’s launch review uses 90%.

## Where to intervene

First, reconcile pre-shift checks and late releases. Then run a limited parts pilot, with the original release rules intact. The leading recorded reasons for Austin’s late or missed shifts are shown below. These reasons come from simulation rules. A live investigation would need timestamps and independent review.

| Recorded reason | Late | Missed | Share of exceptions |
|---|---:|---:|---:|
| Pre-Trip Sensor Calibration Fail | 111 | 28 | 35.6% |
| Charging Queue Delay | 74 | 19 | 23.9% |
| Bay/Staging Congestion | 55 | 10 | 16.7% |
| Late Return from Maintenance | 4 | 50 | 13.8% |
| Software OTA Hold | 24 | 15 | 10.0% |

## Capacity experiment

At 50 vehicles, **technician + bay + stock** gives the highest mean on-time dispatch at **83.40%**. Its 10th to 90th percentile range across runs is 82.60% to 84.08%.

At this size, **stock** has the lowest estimated cost per recovered service hour, **$8.47**. It costs $4,500 per month for 531.2 hours of additional availability. A ±25% change in that input price moves the estimate to $6.35–$10.59 with demand fixed.

To qualify, an option must meet all three thresholds together in at least 90% of the 30 replays. Select the lowest incremental monthly cost among qualifying options. A dash means no positive recovery.

| Vehicles | Lowest-cost qualifying option |
|---:|---|
| 25 | None qualifies |
| 35 | None qualifies |
| 50 | None qualifies |

### Mean outcomes across runs

| AVs | Additional resources | Ready | MTTR h | P90 h | On time | Missed | $/mo | Hours back | $/hour | Passes |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | current allocation | 88.33% | 5.59 | 11.37 | 83.23% | 144.5 | 0 | 0.0 | — | 0/30 |
| 25 | stock | 88.86% | 4.75 | 8.96 | 83.70% | 133.0 | 4,500 | 68.3 | 65.85 | 0/30 |
| 25 | bay | 88.61% | 5.21 | 10.04 | 83.48% | 137.7 | 6,000 | 38.4 | 156.15 | 0/30 |
| 25 | bay + stock | 88.95% | 4.62 | 8.27 | 83.76% | 131.0 | 10,500 | 80.3 | 130.72 | 0/30 |
| 25 | technician | 88.33% | 5.59 | 11.37 | 83.23% | 144.5 | 36,000 | 0.0 | — | 0/30 |
| 25 | technician + stock | 88.86% | 4.75 | 8.96 | 83.70% | 133.0 | 40,500 | 68.3 | 592.65 | 0/30 |
| 25 | technician + bay | 89.12% | 4.63 | 8.82 | 83.94% | 124.5 | 42,000 | 105.2 | 399.43 | 0/30 |
| 25 | technician + bay + stock | 89.47% | 4.02 | 7.11 | 84.22% | 118.2 | 46,500 | 147.8 | 314.63 | 0/30 |
| 35 | current allocation | 87.04% | 7.33 | 16.55 | 82.13% | 246.9 | 0 | 0.0 | — | 0/30 |
| 35 | stock | 87.96% | 5.88 | 12.44 | 83.01% | 216.1 | 4,500 | 172.8 | 26.04 | 0/30 |
| 35 | bay | 87.71% | 6.33 | 13.41 | 82.76% | 223.5 | 6,000 | 129.5 | 46.35 | 0/30 |
| 35 | bay + stock | 88.17% | 5.57 | 10.99 | 83.16% | 209.6 | 10,500 | 211.6 | 49.63 | 0/30 |
| 35 | technician | 87.04% | 7.33 | 16.55 | 82.13% | 246.9 | 36,000 | 0.0 | — | 0/30 |
| 35 | technician + stock | 87.96% | 5.88 | 12.44 | 83.01% | 216.1 | 40,500 | 172.8 | 234.36 | 0/30 |
| 35 | technician + bay | 88.73% | 5.13 | 10.30 | 83.68% | 187.9 | 42,000 | 324.3 | 129.49 | 0/30 |
| 35 | technician + bay + stock | 89.17% | 4.39 | 8.15 | 84.07% | 175.4 | 46,500 | 404.6 | 114.93 | 0/30 |
| 50 | current allocation | 83.54% | 12.62 | 28.02 | 78.80% | 530.6 | 0 | 0.0 | — | 0/30 |
| 50 | stock | 85.51% | 9.27 | 20.07 | 80.61% | 433.0 | 4,500 | 531.2 | 8.47 | 0/30 |
| 50 | bay | 85.34% | 9.62 | 20.77 | 80.45% | 440.5 | 6,000 | 492.1 | 12.19 | 0/30 |
| 50 | bay + stock | 86.19% | 8.18 | 17.15 | 81.24% | 397.7 | 10,500 | 718.6 | 14.61 | 0/30 |
| 50 | technician | 83.54% | 12.62 | 28.02 | 78.80% | 530.6 | 36,000 | 0.0 | — | 0/30 |
| 50 | technician + stock | 85.51% | 9.27 | 20.07 | 80.61% | 433.0 | 40,500 | 531.2 | 76.24 | 0/30 |
| 50 | technician + bay | 87.76% | 6.36 | 13.79 | 82.75% | 318.2 | 42,000 | 1,161.7 | 36.15 | 0/30 |
| 50 | technician + bay + stock | 88.48% | 5.24 | 10.53 | 83.40% | 286.2 | 46,500 | 1,349.0 | 34.47 | 0/30 |

### How to read the experiment

1. Sample whole Austin vehicle histories with replacement from the last 30 days, using seeds 100–129. Every option at a given fleet size sees the same jobs, cancellations, charges and shifts for each seed. Demand grows in proportion to vehicles. Repeated vehicle histories preserve daily timing and can accentuate peaks.
2. Replace recorded intake with 15 minutes plus a queue for 2 dedicated bays and 2 concurrent technicians. These are assumed allocations within the site's total staff and bays. Jobs hold a bay during parts waits and release the technician. One technician alone cannot expand capacity when every bay is occupied.
3. Test an extra staffed position across shifts ($36,000/month), an extra bay ($6,000) and parts stocking ($4,500 for 60% shorter parts waits). These are illustrative monthly amounts. They exclude build-out, charging expansion, training and revenue.
4. Compare each option with the same-size replay using current allocation. Count reductions in unioned maintenance time during 06:00–24:00. Divide monthly cost by mean hours recovered. These are potential service hours. No passenger demand or revenue is inferred. P90 is the mean of within-run corrective repair percentiles.
5. Start the replay with empty queues. Count downtime within the 30-day period and follow jobs to clearance for repair time. The replay uses the original pre-shift recheck times and charging totals. Its baseline can differ from the original telemetry. Missing carry-in work and frozen non-maintenance delays limit extrapolation.

## Release reconciliation

Snapshot `c1ab0ca18bfc` · Seed 42 · 2026-06-01 to 2026-11-27 · 36,000 vehicle-days · 7,028 work orders.

Of **117,557** scheduled shifts, **112,746** departed and **4,811** were missed. Maintenance held 2,768 non-cancelled proposals, of which 2,491 missed the release window. The [SQL audit](../sql/release_audit.sql) found **0** departures in open work orders and **0** inconsistent statuses.

Scheduled vehicle and time are immutable. The model waits through the last blocking interval, including an assumed 06:30 retest after a failed morning check. A release exactly at clearance is permitted. A cancellation or delay beyond 30 minutes leaves the departure and observed delay empty. No replacement vehicle is assumed. Shift timing and daily service hours are separate models.

## Six-depot comparison

| Depot | Ready | MTTR | On time | Peer score | Fixed score |
|---|---:|---:|---:|---:|
| FCS-01 | 91.79% | 2.561 h | 93.83% | 92.7 | 99.37 |
| LAS-01 | 89.87% | 3.298 h | 90.49% | 74.8 | 96.49 |
| SFO-01 | 89.40% | 4.161 h | 87.22% | 51.4 | 93.22 |
| SEA-01 | 89.59% | 4.412 h | 85.45% | 41.0 | 87.15 |
| LAS-02 | 88.11% | 5.425 h | 80.75% | 13.1 | 74.04 |
| AUS-01 | 87.73% | 5.699 h | 79.30% | 0.0 | 64.34 |

Readiness, MTTR, utilization, turnaround, downtime and on-time dispatch enter the peer score with weights of 25/18/15/12/12/18 percent. Min–max scaling makes a zero possible even when a depot has meaningful capacity. The workbook uses fixed targets with 25/20/15/10/10/20 percent weights. It awards 70 at the watch level and 100 at target, with linear interpolation clipped to 0–100. Neither composite decides a launch.

## Weekly network control limits

The individuals chart uses the weekly mean ± 2.66 times the mean absolute successive change. A signal here means a point outside the limits. The final week can be partial. These descriptive limits are separate from business targets.

| Metric | Center | Lower | Upper | Signals |
|---|---:|---:|---:|---:|
| Readiness (%) | 89.550 | 88.986 | 90.114 | 0 |
| Corrective MTTR (h) | 4.325 | 3.770 | 4.880 | 1 |

## Separate network what-if model

The full network starts at 89.54% readiness, 4.343 h corrective MTTR and 86.94% on time. Cutting intake and parts waits by 40%, diagnosis and calibration by 30%, fault frequency by 15% and staging failures by 38% yields 90.43%, 3.308 h and 89.59% respectively. The model applies a 0.90 response factor to reductions in corrective downtime, capped at 65% of maintenance-related failures. These assumptions require validation.

The [network model](../src/simulator_model.py) operates on aggregate hours and failures. Do not add its estimates to the Austin queue replay. Any annualized hours assume constant demand and operating conditions. The California comparison is separate from these simulated results.

## Decision owner and follow-up

The depot manager reviews the [launch checklist](../playbooks/03_domicile_launch_fmea_aus01.md) after a 30-day pilot. Use a matched comparison of work type and shift. Review missed assignments, parts spending and repeat work weekly. Stop on any release conflict. Keep the fleet at its current size if a threshold fails or sign-off is missing.

[Dashboard preview](figures/dashboard.png) · [Weekly trends](figures/01_fleet_readiness_utilization_trends.png) · [Dispatch causes](figures/05_ontime_dispatch_root_causes.png) · [Scenario comparison](figures/06_optimization_scenarios_impact.png)
