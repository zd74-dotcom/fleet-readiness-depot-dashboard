# SPEC-04: Jira / CMMS Work-Order Intake-Form Specification

- **Purpose:** Eliminate unstructured ticket descriptions, missing hardware/subsystem metadata, surprise parts stockouts, and misrouted bays across all 6 domiciles.
- **Problem Addressed:** Missing pre-job triage data drives **`29.2%` NVA waiting** (`Intake Queue` `19.6%` + `Parts Wait` `9.6%`) and prevents clean cohort analytics (e.g., `Gen-3.1` vs. `Gen-3.2` fault attribution).

---

## 1. Mandatory Create-Screen Schema (Hard Required Before Submit)

| Field Name | Jira / CMMS Key | Type | Allowed Values / Validation | Why Mandatory |
| :--- | :--- | :--- | :--- | :--- |
| **Vehicle ID** | `cf_vin` | Single-select (scan/QR) | `AV-001` … `AV-200` (regex validated) | Ties WO to daily conservation & repeat-fault (`7d comeback`) tracker. |
| **Depot ID** | `cf_depot` | Auto-fill / Select | `FCS-01`, `LAS-01`, `SFO-01`, `SEA-01`, `LAS-02`, `AUS-01` | Scopes depot SLA, bay queue, and parts inventory bin. |
| **Hardware Gen** | `cf_hw_gen` | Auto-lookup from VIN | `Gen-3.1`, `Gen-3.2` | Prevents missing-generation records; supports fixed-effects reliability analysis. |
| **Work Order Type** | `cf_wo_type` | Radio | `Unscheduled Corrective` · `Scheduled PM` · `Field Recovery` | Keeps PM separate from corrective MTTR & prevents interval overlap. |
| **Subsystem Code** | `cf_subsystem` | Select | `PREV`, `SENS`, `BATT`, `CHAS`, `COMP`, `CABN`, `TELE` | Powers automated Pareto tracking & bay/skill routing. |
| **Safety-Critical Flag** | `cf_safety_crit` | Boolean | `Yes` / `No` (defaults `Yes` if DTC severity `≥ 3`) | Triggers immediate **STOP-WORK** & dual-badge Release Gate `G4`. |
| **HV / LOTO Required** | `cf_hv_loto` | Boolean | `Yes` / `No` (auto-checked if `cf_subsystem = BATT`) | Locks CMMS `Close WO` until `G1` LOTO clearance photo + badge attached. |
| **Pre-Job Parts Status** | `cf_parts_ready` | Select | `No Parts Needed` · `In-Stock (Kitted)` · `Backorder (ETA req.)` | Stops techs from pulling pods into a bay only to sit in `Parts Wait`. |
| **Fast-Track Eligible** | `cf_fast_track` | Auto-computed | `TRUE` iff `est_hrs <= 2.0` & `cf_hv_loto == No` & `cf_parts_ready != Backorder` | Routes quick-turn jobs (`CABN`, `TELE`, lens swap) out of heavy bay queue. |
| **Next Shift Cutoff** | `cf_pullout_ts` | Timestamp (ISO-8601) | Next scheduled shift pull-out (`06:00` / `10:00` / `15:00` / `20:00`) | Replaces FIFO ordering with deadline-driven queue prioritization. |
| **Delay Root Cause** | `cf_delay_code` | Required if overdue | `Late Return Maint`, `Calib Fail`, `Charging Queue`, `Bay Congestion`, `OTA Hold` | Ensures clean weekly dispatch attribution (`0` blank causes). |

---

## 2. Automated Workflow Routing & Status Transitions

```text
[NEW]
  ├── If Safety-Critical = Yes         ──► Page Shift Lead + EHS (<5 min ACK) ──► Priority Queue 0
  ├── If Backorder (Parts Wait)        ──► Hold in Outdoor Staging (do NOT block bay) + Auto-PO alert
  ├── If Fast-Track Eligible = TRUE    ──► Route to Dedicated <2h Fast-Track Bay (Cart Pre-Kitted)
  └── Else (Standard / HV Bay)         ──► Route to Next Available Certified Bay (ordered by Next Shift Cutoff)

[IN DIAGNOSTICS] ──► [IN REPAIR] ──► [G1: HV/LOTO CLEAR (if BATT)] ──► [G2: CALIB RIG QA] ──► [READY / STAGED]
```

---

## 3. SLA Timers, Aging Alerts & Closure Locks

| Trigger Condition | Automated Action | Recipient |
| :--- | :--- | :--- |
| `NEW` (Intake Queue) `> 30 min` (`Fast-Track`) or `> 60 min` (`Standard`) | Amber Slack/CMMS ping | Bay Coordinator & Depot Shift Lead |
| `Parts Wait` `> 2 h` with no vendor ETA | Escalate PO to hot-shot courier queue | Parts / Supply Chain Lead |
| Total WO age `> 4.5 h` (`MTTR SLA`) | Red aging flag on Shift Handoff Board | Maintenance Manager |
| `cf_hv_loto = Yes` without `G1` LOTO attachment | **Hard block** on `Close WO` transition | Technician (self-enforced gate) |
| `cf_subsystem ∈ {SENS, CHAS}` without `G2` Rig Pass ID | **Hard block** on `READY` status | Calibration Tech Lead |
| `cf_safety_crit = Yes` or 7-day repeat VIN/subsystem | **Hard block** requiring 2nd unique badge (`G4`) | QA / Safety Inspector |

---

## 4. Data Hygiene & Dashboard Integration
- **Weekly Export Contract:** Every Monday `06:00`, sync closed/open WOs to `fleet_ops.sqlite` / Google Sheets SPC tab (`Weekly_SPC_Control_Log` in [Excel Scorecard](../deliverables/Depot_Readiness_Scorecard_and_Model.xlsx)).
- **Missing-Data Target:** `< 0.5%` blank or `"Other"` subsystem codes; `0%` duplicate open WOs per VIN/timestamp window (enforcing the PM-vs-corrective overlap guard).
