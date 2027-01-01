# Shift handoff and maintenance release

**Purpose.** Preserve the original assignment and document what prevented an on-time departure. This exercise describes a simulated dispatch desk. A real operator would supply its own approved safety procedures and authorized release personnel.

## Who owns the decision?

| When | Owner | Action | Record |
|---|---|---|---|
| Shift planning | Dispatcher | Freeze the shift ID, planned vehicle and scheduled time. | Original roster and schedule version |
| Before the morning shift | Maintenance lead | Review open jobs, expected completion and missing approvals. | Work order ID and blocking reason |
| At the readiness check | Shift lead | Review the status of every planned vehicle. Escalate missing or conflicting records. | Gate result and recheck time |
| At dispatch | Dispatcher | Check vehicle identity and the latest clearance record again. Preserve delays and cancellations. | Actual departure, status and reason |
| Shift close | Operations analyst | Run the [release audit](../sql/release_audit.sql) and investigate each exception with the owner. | Counts and reconciliation log |

## Simulated decision rules

1. A hold covers the interval from opening through the instant before clearance. A second open job can extend the hold. At second-level timestamp precision, departure at clearance is allowed.
2. A failed 06:00–06:15 readiness check introduces a 06:30 recheck. In this simulation a completed recheck clears that constraint only. Any remaining maintenance hold still applies.
3. Use the later of the proposed departure and the recheck, then advance through any blocking work orders. Compare with the original scheduled time. Up to five minutes late counts as on time. More than five through 30 minutes counts as late.
4. A cancellation or a release after 30 minutes counts as missed. Leave actual departure and measured delay blank. Retain the proposed time and earliest availability for diagnosis. The simulation has no spare vehicles.
5. In a future substitution pilot, preserve the planned vehicle and record the actual substitute in a separate field. Audit the vehicle that departs. Keep one assignment in the denominator.

## Handoff record

| Assignment | Scheduled | Vehicle | Blocker | Next check | Owner | Decision |
|---|---|---|---|---|---|---|
| Illustrative A | 06:10 | AV-A | Recheck until 06:30, job clears 06:34 | 06:34 | Dispatch | Late by 24 min if released then |
| Illustrative B | 06:10 | AV-B | Work order clears 06:41 | 06:40 | Shift lead | Missed, no departure |

The receiving lead confirms outstanding holds, owners and next checks. Escalate any release conflict immediately and pause the pilot for reconciliation. An empty exception list verifies a timing rule only. The model has no physical inspection, roadworthiness or safety outcome data.
