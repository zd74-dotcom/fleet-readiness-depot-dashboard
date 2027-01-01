# FMEA-01: Domicile Launch Stress-Test — `AUS-01` Scaling (25 → 50 AVs)

- **Site:** `AUS-01` — Austin East Ramp-Up (Texas)
- **Current Footprint:** **25 AVs**, **7 maintenance bays**, **12 DC fast chargers**, **14 technicians**
- **Baseline (180d → Last 30d):** Readiness **`87.82%` → `88.86%`** (`+1.04 pp` recovery!) · MTTR **`5.60 h` → `4.76 h`** · OTD **`82.02%` → `85.66%`** · Parts-delayed WOs **`22.0%`** (last 30d)
- **Stress Scenario:** Doubling fleet density (`2×` to **50 AVs**) ahead of commercial launch without scaling depot bottlenecks proportionally (`Bay ratio: 3.6 → 7.1 AV/bay`; `Charger ratio: 2.1 → 4.2 AV/DCFC`).
- **Scoring Scale (1–10):** `S` = Severity · `O` = Occurrence · `D` = Detection (higher = harder to detect) · `RPN = S × O × D` (Action threshold: **RPN ≥ 120** or **S ≥ 9**).

---

| ID | Failure Mode (at 50 AVs) | Potential Effect | S | O | D | Init RPN | Recommended Mitigation | Owner (R) | Post S/O/D | Target RPN |
| :--- | :--- | :--- | :-: | :-: | :-: | :-: | :--- | :--- | :-: | :-: |
| **F1** | **HV Safety / LOTO Verification Bypass** under launch schedule pressure | Catastrophic technician arc-flash/shock injury; regulatory shutdown. | 10 | 2 | 3 | **60** *(S≥9)* | Hard-lock CMMS `Close WO` until photo + dual-badge LOTO sign-off (`100%` gate). | HV Safety Officer | 10 / 1 / 1 | **10** |
| **F2** | **Sensor Calibration Rig Escape** (compressed soak time during peak pull-out) | On-road perception fault, safety-critical disengagement, or crash risk. | 10 | 3 | 5 | **150** | Enforce `G2` auto-certificate lock (`MIN_DIAG_CALIB_RETENTION = 0.35`); zero manual overrides. | Calibration Lead | 10 / 1 / 2 | **20** |
| **F3** | **Evening Peak (15:00–20:00) DCFC Saturation** (`4.2 AV/charger`) | Missed/late Evening Peak pull-outs; OTD drops below `80%`. | 8 | 8 | 4 | **256** | Deploy SoC-aware charger scheduler (defer `>65%` SoC) + approve **+6 DCFC pedestals** before AV #36 arrives. | Facilities / Dispatch Lead | 8 / 3 / 2 | **48** |
| **F4** | **Critical Spares Stockout (`SENS` / `BATT` thermal)** (`22%` parts-delayed today) | Multi-day pod AOG; readiness falls `<85%` during heat waves. | 8 | 7 | 4 | **224** | Pre-position 2-week safety stock indexed to Austin fault rate + vendor VMI SLA (`<24h` hot-shot). | Parts / Supply Lead | 8 / 3 / 2 | **48** |
| **F5** | **Maintenance Bay Gridlock** (`7.1 AV/bay`; `<2h` jobs blocked behind HV) | Corrective MTTR spikes `>6.5 h`; `Late Return` exceeds `35%` of delays. | 7 | 8 | 4 | **224** | Dedicate Bay 7 as `<2h` Fast-Track lane; stagger PM to `01:00–05:00`; add `+2` bays at AV #40 gate. | Maintenance Lead | 7 / 3 / 2 | **42** |
| **F6** | **Mid-Shift OTA Software Rollout Hold** (`11.3%` baseline delays) | Fleet-wide simultaneous reboot/hold blocking `06:00` or `15:00` wave. | 7 | 6 | 3 | **126** | Enforce rolling `10%` canary batches strictly inside `01:00–04:30` maintenance window. | AV Software Ops | 7 / 2 / 2 | **28** |
| **F7** | **Disabled Bidirectional Pod Field Extraction Delay** (no wheel, requires tug/dolly) | Stranded pod blocks Austin arterial lane; SLA breach & public friction. | 8 | 5 | 5 | **200** | Stage 2nd field-recovery dolly van + Mission Control `30-min` extraction escalation trigger. | Field Ops Lead | 8 / 3 / 2 | **48** |
| **F8** | **Shift Handoff WIP Information Loss** (Night → Morning Peak) | Duplicate work, orphaned open WOs, missing HV status callouts. | 7 | 6 | 5 | **210** | Mandatory 5-min digital handoff board in Jira/CMMS + 3rd-shift overlap window (`15 min`). | Depot Shift Lead | 7 / 2 / 2 | **28** |
| **F9** | **Extreme Heat HV Thermal Derating** (Austin summer ambient `>38°C`) | Slower DCFC charge curve + higher `BATT` fault rate (`>0.55/1k km`). | 7 | 6 | 4 | **168** | Shaded charging canopy + pre-cooling protocol prior to fast-charge plug-in; trend thermal DTCs weekly. | Fleet Reliability Eng | 7 / 3 / 2 | **42** |
| **F10** | **Technician Staffing / Skill Bottleneck** (`14` techs → `3.6 AV/tech`) | Overtime fatigue, higher 7d comeback rate (`>4%`), skipped diagnostics. | 8 | 5 | 4 | **160** | Gate fleet scaling past `35` AVs on hiring **`+8` certified techs** (`≤2.3 AV/tech`) with LOTO/calib sign-off. | Site Ops Manager | 8 / 2 / 2 | **32** |

---

## Go / No-Go Scaling Gates (`AUS-01`: 25 → 35 → 50 AVs)

1. **Gate A (Before AV #36):** `F3` (charger scheduler live + `+6` DCFC installed), `F4` (`SENS`/`BATT` VMI safety stock active, parts-delayed WOs `<10%`), `F6` (canary OTA freeze live).
2. **Gate B (Before AV #45):** `F5` (`+2` bays commissioned + fast-track lane PCE `≥75%`), `F10` (`+8` certified techs onboarded), `F2`/`F1` zero safety escapes for `60` consecutive days.
3. **Weekly Readiness Gate:** `AUS-01` sustains `last_30d` readiness **`≥ 88.0%`** (currently `88.86%`), MTTR **`≤ 4.5 h`** (currently `4.76 h`), and OTD **`≥ 90.0%`** (currently `85.66%`).
