# RCA-01: 5-Whys, Fishbone (6M) & Value-Stream Map — Late Return from Maintenance

- **Target Defect:** `Late Return from Maintenance` — **#1 Dispatch Delay Root Cause**
- **Baseline Impact (180d, Simulated `seed=42`):** **3,697 delayed/missed events** (`27.3%` of all `13,563` non-on-time dispatches; `3,275` late + `422` missed; **`24.2 min` avg delay**).
- **Network Context:** On-Time Dispatch is **`88.29%`** vs. **`94.0%`** target (`−5.71 pp` gap); Maintenance TAT PCE is **`70.8%`** (`29.2%` pure NVA wait).

---

## 1. 5-Whys Drill-Down

| Level | Question | Verified Finding (From 180d Depot Data) |
| :--- | :--- | :--- |
| **Problem** | Why are `3,697` shift pull-outs (`27.3%`) late or missed due to maintenance? | Pods remain open in maintenance past their scheduled `06:00` / `15:00` shift dispatch cutoff. |
| **Why 1** | Why do work orders run past the shift cutoff? | Corrective MTTR averages **`4.35 h`** (P90 **`7.72 h`**; lagging `AUS-01` `5.60 h`, `LAS-02` `5.46 h`), eroding buffer before peak shifts. |
| **Why 2** | Why does corrective MTTR carry a heavy `7.72 h` P90 tail? | **`34.9%`** of corrective MTTR is non-value-added waiting: **`Intake & Bay Queue` (`0.962 h`)** + **`Parts & Spares Wait` (`0.556 h`)** = **`1.518 h`** per corrective WO. |
| **Why 3** | Why are pods waiting `~1.52 h` before/during repair? | Minor `<2h` `CABN`/`TELE`/lens jobs queue FIFO behind multi-hour `BATT`/`CHAS` jobs; critical spares (`SENS` LiDAR/camera modules, `BATT` thermal valves) stock out at ramp-up depots (`AUS-01` `22.0%` parts-delayed in last 30d vs. `FCS-01` `6.3%`). |
| **Why 4** | Why aren't queues triaged and spares pre-positioned before pull-out? | Depot CMMS intake lacks mandatory fault-subsystem, severity, and pre-job parts-check fields — so dispatch/techs discover missing parts and calibration needs *after* the pod occupies a bay. |
| **Why 5 (Root Cause)** | Why do depots operate reactive FIFO intake instead of SLA-based pull? | **No standardized domicile intake spec, reorder-point min/max kitting, or peak-window fast-track lane** across rapidly ramping domiciles (`AUS-01`, `LAS-02`, `SEA-01`). |

---

## 2. Fishbone (6M) Root-Cause Matrix

| Category (6M) | Contributing Causes | Operational Mitigation |
| :--- | :--- | :--- |
| **Man (People)** | Shift handoff gaps between Night → Morning Peak; uneven HV/calib certification across ramping sites (`AUS-01` 14 techs vs `FCS-01` 28 techs). | Standardized 5-min handoff checklist ([SOP-01](01_preshift_maintenance_release_sop.md)); cross-train 2nd-shift techs on LOTO & calibration rigs. |
| **Machine (Fleet/Bays)** | `SENS` (`21.6%` DT) & `BATT` (`16.3%` DT) drive long P90 tails; shared bays mix `<2h` quick-turn and `>6h` HV repairs; `Gen-3.1` vs `Gen-3.2` mix differences. | Dedicate 1 bay as `<2h` Fast-Track lane; pre-stage dual sensor-rig uptime checks; track depot-adjusted hardware fault rates. |
| **Method (Process)** | FIFO bay queuing instead of WSJF / pull-out deadline priority; missing pre-job kitting; OTA updates pushed near peak shifts (`11.3%` delays). | Implement Jira/CMMS intake spec ([SPEC-04](04_jira_cmms_intake_spec.md)); lock OTA push window to `01:00–04:30`; pull-out deadline priority board. |
| **Material (Spares)** | No depot-specific min/max reorder points on `SENS` modules, thermal valves, and brake/tire kits (`Parts Wait` spikes at `LAS-02` & `AUS-01`). | Fault-rate-indexed safety stock & vendor VMI replenishment; visual 2-bin Kanban for top 20 consumables. |
| **Measurement (Data)** | Relative `N=6` min-max composite masked `AUS-01`'s improvement (`88.86%` last-30d); lack of real-time WIP aging alerts `>4h`. | Switch to target-anchored 3-tier RAG scorecard + weekly **XmR SPC** log ([Excel Scorecard](../deliverables/Depot_Readiness_Scorecard_and_Model.xlsx)). |
| **Mother Nature (ODD)** | `SEA-01` wet-weather sensor fouling (`0.81h` calib mean vs `0.47h` FCS-01); `LAS-01/02` extreme heat HV thermal stress. | Automated enclosure hydrophobic checks pre-shift at `SEA-01`; thermal pre-conditioning before DC fast charging at `LAS-01/02`. |

---

## 3. VA / BVA / NVA Decomposition (All 7,067 Work Orders)

| Maintenance Stage | Lean Class | Mean (h) | Share of TAT | Keep / Optimize / Eliminate |
| :--- | :---: | ---: | ---: | :--- |
| **Active Repair / Swap** | **VA** | `1.386` | **37.9%** | Protect quality; pre-stage kitted tools & torque specs. |
| **Diagnostics & Log Triage** | **BVA** | `0.594` | **16.3%** | Streamline via automated DTC log pre-parsing (hard `35%` floor). |
| **AV Sensor Calib & QA** | **BVA** | `0.607` | **16.6%** | Safety-critical — optimize rig scheduling only (hard `35%` soak floor). |
| **Intake & Bay Queue** | **NVA** | `0.715` | **19.6%** | **Eliminate/Cut:** `<2h` fast-track lane + peak-shift tech alignment. |
| **Parts & Spares Wait** | **NVA** | `0.351` | **9.6%** | **Eliminate/Cut:** Pre-job parts check + 2-bin Kanban at `LAS-02`/`AUS-01`. |
| **Total (PCE = 70.8% VA+BVA)** | — | **`3.654`** | **100.0%** | **29.2% pure NVA wait targeted first.** |

---

## 4. TIMWOODS 8-Waste Assessment

| Waste | Depot Manifestation | Target Countermeasure |
| :--- | :--- | :--- |
| **T — Transportation** | Tow/tug shuffling of non-drivable pods between outdoor lot, charger, and bay. | Zone fast-track bay adjacent to staging lane & pull-out gate. |
| **I — Inventory** | Excess dead stock of low-turn parts alongside stockouts of `SENS`/`BATT` criticals. | ABC/XYZ fault-rate reorder points at `LAS-02` & `AUS-01`. |
| **M — Motion** | Techs walking back/forth to crib mid-WO for torque kits and consumables. | Point-of-use rolling crash carts pre-kitted per subsystem. |
| **W — Waiting** | `0.715h` bay queue + `0.351h` parts wait + Evening Peak charger queues (`22.5%` delays). | Smart SoC charger scheduling + pre-job kitting gate. |
| **O — Overproduction** | Premature midday top-off charging (`>65%` SoC) consuming scarce 15:00–20:00 plugs. | SoC-aware defer rule protecting peak-window DCFCs. |
| **O — Overprocessing** | Redundant paper/spreadsheet logs re-keyed into CMMS after shift close. | Single Jira/CMMS ticket source of truth feeding Sheets/dashboard. |
| **D — Defects** | Pre-trip sensor calibration fails (`24.5%` delays) & repeat faults requiring bay return. | G2 calibration soak gate + dual sign-off on 7d comebacks. |
| **S — Skills (Underused)** | Certified HV/calib techs doing cabin cleaning or manual log entry. | Separate `CABN` quick-turn ops from certified AV tech bays. |

---

## 5. As-Is vs. To-Be Workflow Swimlane

```mermaid
flowchart LR
    subgraph ASIS["As-Is (FIFO Intake — 4.35h Corrective MTTR, 29.2% NVA)"]
        A1["Pod Fault\n(On-Road / Gate)"] --> A2["FIFO Bay Queue\n(0.96h wait)"]
        A2 --> A3["Manual Diagnostics\n(0.77h)"]
        A3 --> A4{"Part in Bay?"}
        A4 -- "No" --> A5["Parts Wait\n(0.56h)"]
        A5 --> A6["Active Repair\n(1.40h)"]
        A4 -- "Yes" --> A6
        A6 --> A7["Sensor Calib QA\n(0.66h)"]
        A7 --> A8["Peak Charger Queue\n(88.3% OTD)"]
    end

    subgraph TOBE["To-Be (SLA Pull + Fast-Track + Safety Gates — 3.31h MTTR, 91.0% OTD)"]
        B1["Auto DTC Ticket\n(Pre-Parsed Log)"] --> B2{"<2h Non-HV\n& Kitted?"}
        B2 -- "Yes" --> B3["Fast-Track Lane\n(Parts Staged)"]
        B2 -- "No" --> B4["HV / Heavy Bay\n(Pre-Kitted Parts)"]
        B3 --> B5["Repair + G1 LOTO\n(Protected Active)"]
        B4 --> B5
        B5 --> B6["G2 Calib Rig QA\n(35% Soak Floor)"]
        B6 --> B7["SoC-Aware Staging\n(Peak Plug Priority)"]
    end
```
