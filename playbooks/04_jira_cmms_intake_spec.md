# Maintenance intake and dispatch records

This specification describes a proposed ticketing and maintenance workflow. The [simulator](../src/simulate_fleet_data.py) exports the fields in the first table. Integration with a live ticketing system would require the additional controls below.

| Entity | Required fields | Validation |
|---|---|---|
| Work order | `work_order_id`, `vehicle_id`, `depot_id`, `work_order_type`, `subsystem_code`, `severity`, `opened_at`, `cleared_at` | Unique ID, known vehicle and depot. No clearance before opening. Live orders may stay open. |
| Stage durations | `intake_queue_hrs`, `diagnostics_hrs`, `parts_wait_hrs`, `active_repair_hrs`, `calibration_qa_hrs` | Nonnegative hours summing to `total_tat_hrs`. |
| Planned shift | `dispatch_id`, `vehicle_id`, `scheduled_dispatch_at`, `shift_name` | One record per planned slot. Retain cancelled slots. |
| Clearance evidence | `proposed_dispatch_at`, `retest_until`, `maintenance_hold`, `available_at`, `cancelled` | Preserve the pre-hold proposal. Compare at second precision. |
| Outcome | `actual_dispatch_at`, `dispatch_delay_mins`, `status`, `delay_root_cause` | Missed slots have no actual timestamp or measured delay. Recompute status from the original schedule. |

## State transitions and alerts

1. **Intake → diagnosis.** Record vehicle, subsystem, reported fault, severity, owning team and event time. Route missing identifiers to an exception queue.
2. **Diagnosis → waiting or active repair.** Log each change of owner and reason. Separate waiting for a part from time spent repairing. Notify the shift lead if estimated clearance enters the next scheduled shift.
3. **Repair → verification → clearance.** Require the designated reviewer, source record and completion evidence. A live system must treat a missing clearance timestamp as an open hold.
4. **Dispatch → reconciliation.** Re-run the hold check at departure. Flag a missed shift when a slot is cancelled or no release is possible within 30 minutes. Escalate a release conflict immediately. Compare dispatch totals at shift close.

## Before any real integration

Add unique change IDs, role-based approvals, time zones, a history of reason-code changes, bay and technician occupancy, parts transactions and replacement vehicle IDs. Keep original and actual vehicles separate. Test duplicate events, clock drift, reopens and events received out of order. Simulated dates use a common local clock with no daylight-saving adjustments. The [SQL controls](../sql/kpi_views.sql) assume completed simulation records.
