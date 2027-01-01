# SOP-01: Pre-Shift Readiness Gate & Maintenance Release (AV Pod Domicile)

| Field | Value |
| :--- | :--- |
| **Document ID** | `SOP-DOM-001` (Rev 1.0) |
| **Applies To** | All 6 Domiciles (`FCS-01`, `LAS-01`, `SFO-01`, `SEA-01`, `LAS-02`, `AUS-01`) — 1st / 2nd / 3rd Shifts |
| **Vehicle Class** | Purpose-built, bidirectional, steering-wheel-free EV/AV pods (`Gen-3.1` & `Gen-3.2`) |
| **Target SLA** | Pre-Shift 06:00 Gate **≥ 92.0%** (stretch **95.0%**) · On-Time Dispatch **≥ 94.0%** · Safety Escapes **0.0%** |
| **Owner / Approver** | Owner (R): Depot Shift Lead · Approver (A): Site EHS & Fleet Ops Manager |

---

## 1. Purpose & Non-Negotiable Safety-First Policy
Ensure every autonomous pod released to commercial revenue service is **physically safe, sensor-calibrated, HV-verified, and SoC-ready** before dispatch pull-out.

> **Fast-Track Lane Boundary (Safety Floor Justification):**  
> Our `<2h` fast-track triage lane reduces **Intake & Bay Queue (`19.6%` of TAT)** and **Parts Wait (`9.6%` of TAT)** *only*. It **never** compresses or bypasses `Active Repair`, `Diagnostics`, or `Sensor Calibration QA`. In the optimization model, `MIN_DIAG_CALIB_RETENTION = 0.35` enforces a hard **35% physical soak-time & test-floor** on diagnostics/calibration — zero time may be cut below validated rig convergence standards.

---

## 2. Hard Safety & Quality Release Gates (All 4 Required)

| Gate | Requirement | Verification Artifact | Stop-Work Rule |
| :--- | :--- | :--- | :--- |
| **G1 — HV & LOTO Clearance** | Any `BATT` / thermal / drivetrain WO completes NFPA 70E zero-energy check, Lockout-Tagout (LOTO) tag removal, and dual-badge verification. | Photo of cleared disconnect + badge timestamp in CMMS (`100%` target). | CMMS `Close WO` button locked until G1 verified. |
| **G2 — Sensor Calibration Rig QA** | Any `SENS`, `CHAS`, or windshield/enclosure WO passes automated multi-sensor LiDAR/camera/radar alignment rig + minimum soak time (`≥ 97.0%` FTR pass target). | Rig pass certificate auto-attached to VIN (`Pass/Fail`). | Fail → hold in bay; escalate to Calibration Tech Lead; **never override**. |
| **G3 — Automated Pre-Shift 06:00 Gate** | Automated check confirms SoC ≥ shift minimum, tire pressure/brake health, cabin cleanliness, OTA build match, and zero active safety DTCs. | Pre-shift gate dashboard (`READY` status). | Any fault → auto-swap spare AV from idle-ready pool & log delay code. |
| **G4 — Independent Release Sign-Off** | For Safety-Critical (`SEV-1/2`) or 7-day repeat faults (`comeback`), a **second technician** signs off before staging release. | Dual-badge release in Jira/CMMS (`7d comeback ≤ 3.0%`). | **Zero tolerance:** 1 safety escape triggers immediate stand-down & CAPA. |

---

## 3. Standard Work Flow (Bidirectional AV Pod)

1. **Pod Intake & Tow/Tug Handling (0–10 min):**
   - Disabled steering-wheel-free pods cannot be manually driven onto bays. Use **certified bidirectional pod tug/dolly** with wheel chocks and remote e-stop active; notify **Mission Control** when field extraction SLA exceeds `30 min` (`urban`) or `45 min` (`outer ODD`).
2. **Triage Routing (`<2h` Fast-Track vs. Heavy Bay):**
   - **Fast-Track Lane:** Non-safety `CABN` cleaning/door latch, minor `TELE` antenna reset, or pre-kitted sensor lens swap (`<2h` target, parts in staging cart).
   - **Standard / HV Bay:** `BATT` thermal/HV, `CHAS` brakes/tires, multi-hour `SENS` harness repair, or `COMP` compute swaps.
3. **Repair, LOTO Removal & Sensor Rig QA:**
   - Complete active repair, clear G1 (if HV), execute G2 calibration rig QA, and run automated post-repair heartbeat test.
4. **Staging & DC Fast-Charge Handoff:**
   - Move cleared pod to **SoC-priority staging lane** before the `15:00–20:00` Evening Peak pull-out window. Defer non-urgent top-offs (SoC `> 65%`) to midday/overnight slots to protect peak pull-outs.
   - Notify Dispatch Controller **≥ 15 min** prior to scheduled shift pull-out.

---

## 4. 1st / 2nd / 3rd Shift Handoff Checklist (5-Minute Standup)

- [ ] Active WIP count by bay (`In-Queue`, `Waiting Parts`, `In-Repair`, `In-Calib`).
- [ ] Every **HV / LOTO-locked pod** called out by VIN, lock owner, and expected clearance time.
- [ ] Top 3 **overdue WOs (`> 6h` elapsed)** with assigned owner and next action timestamp.
- [ ] Spare AV reserve ready for `06:00` / `15:00` peak pull-outs + any **chargers offline / degraded**.
- [ ] Pending **OTA rollouts** scheduled outside `06:00–10:00` and `15:00–20:00` peaks (preventing `Software OTA Hold` delays — currently `11.3%` of dispatch delays).
