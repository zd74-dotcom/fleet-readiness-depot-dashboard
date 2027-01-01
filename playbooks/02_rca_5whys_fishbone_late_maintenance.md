# Why did the assigned vehicle miss its shift?

**Working hypothesis.** A maintenance delay can consume the dispatch window. A late label alone cannot tell us which stage to change. Start with the [exception breakdown](../reports/fleet_readiness_executive_report.md#where-to-intervene) and the sequence below. This is an investigation plan for the simulated case.

## Five questions before assigning a cause

| Question | Test | Evidence that changes the diagnosis |
|---|---|---|
| Was a departure actually possible? | Join the original shift to the assigned vehicle's hold intervals. | An independent cancellation takes precedence. |
| Did the hold determine the outcome? | Recompute status with the proposed departure and any recheck, before applying maintenance. | A slot already more than 30 minutes late cannot be recovered by faster clearance alone. |
| Where did the work order spend time? | Split intake, diagnosis, parts, repair and calibration. Match job type and severity. | Longer physical work at comparable queue times suggests a different constraint. |
| Was a resource missing? | Compare similar arrivals with different staff, bay and parts availability. | The current log lacks rosters and stock transactions. Request those records before making a causal claim. |
| Which change deserves a pilot? | Inspect matched-seed replays, then measure a limited trial. | Stop if the intervention increases repeated work or misses the cost threshold. |

## Cause map

| Dimension | Possible constraint | Data to collect |
|---|---|---|
| People | Shift coverage | Qualified staffed minutes by shift |
| Equipment | Bay unavailable | Bay in-use and out-of-service intervals |
| Materials | Parts delayed | Request, pick and delivery timestamps by part |
| Method | Jobs share a single queue | Queue entry, job priority and assigned owner |
| Measurement | Timestamp recorded after release | System timestamp versus event timestamp |
| Environment | High simultaneous demand | Shift volume and arrival pattern by hour |

## Trial workflow

| Owner | Current approach | Trial change | Measure |
|---|---|---|---|
| Intake | Record work arrival | Record queue entry and assign an owner | Minutes waiting to start |
| Parts coordinator | Request stock after diagnosis | Reserve selected stock for matched job types | Parts wait, unused stock cost |
| Maintenance | Complete work and record clearance | Preserve every required check and record completion evidence | Corrective MTTR, P90, repeat work |
| Dispatch | Reconcile the assigned vehicle | Surface the next possible departure with an explicit blocker | Missed slots and on-time share |

Classify diagnosis, repair and calibration as active stages for this model. Intake and parts are waits. A wait may still be required. Compare against a matched group and retain all scheduled slots, including missed ones. The [capacity report](../reports/fleet_readiness_executive_report.md#capacity-experiment) quantifies only hypothetical effects.
