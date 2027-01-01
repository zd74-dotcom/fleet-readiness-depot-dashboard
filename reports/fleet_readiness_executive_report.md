# Fleet Readiness & Depot Performance — Executive Analytics Report

> **Dataset Scope:** Simulated autonomous mobility fleet (**200 purpose-built AVs** across **6 depots**, **2026-06-01 → 2026-11-27**, 180 days / ~26 weeks). Includes **36,000** daily vehicle-state records, **7,067** 5-stage maintenance work orders, and **115,840** shift dispatch assignments.
> **Data Integrity Guarantee:** Max 24-hour daily conservation error = `7.11e-15` hrs; max 5-stage work-order TAT conservation error = `3.55e-15` hrs.

---

## 1. Headline Fleet KPIs vs. Operational Targets (Full 180-Day Window)

| KPI | Network Actual | Target | Status | Operational Interpretation |
|---|---:|---:|:---:|---|
| **Vehicle Readiness Rate** | **89.52%** | ≥ 88.0% | ✅ On Target | Share of 24h vehicle-hours ready for commercial service (active + idle-ready) |
| **Pre-Shift Readiness Gate** | **93.01%** | ≥ 92.0% | ✅ On Target | Vehicles passing automated 06:00 sensor/battery check |
| **Mean Time to Repair (Corrective MTTR)** | **4.35 h** | ≤ 4.5 h | ✅ On Target | Median `3.73h` · P90 `7.72h` · Active-only `2.83h` |
| **Fleet Utilization Rate** | **67.55%** | ≥ 68.0% | ⚠️ Below Target | Active autonomous hours ÷ 18h commercial operating window (`56.6%` of ready hours) |
| **Maintenance Turnaround Time (TAT)** | **3.65 h** | ≤ 4.0 h | ✅ On Target | All work orders (Corrective + Scheduled PM) · **PCE: 70.8%** |
| **Total Vehicle Downtime** | **25,774.6 h (2.98%)** | ≤ 4.5% | ✅ On Target | Unscheduled `2.19%` + Scheduled PM `0.79%` (`21.5h/AV/mo`) |
| **On-Time Dispatch Rate** | **88.29%** | ≥ 94.0% | ⚠️ Below Target | Late `10.51%` · Missed `1.20%` · Mean delay `3.73` min |

![Fleet Readiness and Utilization Trends](figures/01_fleet_readiness_utilization_trends.png)

---

## 2. Depot-Level Performance Scorecard

Across the 6 depots, the **Composite Performance Index** spans **0.0** (`AUS-01`) to **92.7** (`FCS-01`), a **92.7-point spread**. Vehicle readiness spreads **3.97 percentage points** between `FCS-01` (91.79%) and `AUS-01` (87.82%) (Welch's *t* = `26.80`, *p* < 0.001).

| Rank | Depot | Archetype | AVs | Readiness | MTTR (h) | Utilization | TAT (h) | Downtime % | On-Time Dispatch | PCE % | Score | Tier |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | **FCS-01** (Foster City, CA) | Benchmark HQ Hub | 35 | 91.79% | 2.56 | 67.38% | 2.25 | 1.41% | 94.08% | 82.1% | **92.7** | Leading |
| 2 | **LAS-01** (Las Vegas, NV) | High-Throughput Commercial | 45 | 89.87% | 3.31 | 77.73% | 2.81 | 2.13% | 90.95% | 77.8% | **73.6** | Leading |
| 3 | **SFO-01** (San Francisco, CA) | Dense Urban ODD | 40 | 89.36% | 4.21 | 71.07% | 3.62 | 3.12% | 88.78% | 74.3% | **49.7** | On Track |
| 4 | **SEA-01** (Seattle, WA) | Wet-Weather ODD | 25 | 89.55% | 4.43 | 62.28% | 3.81 | 3.33% | 86.88% | 72.3% | **39.0** | Needs Action |
| 5 | **LAS-02** (Henderson, NV) | Spares & Bay-Constrained | 30 | 87.98% | 5.46 | 61.34% | 4.65 | 4.28% | 83.05% | 59.5% | **9.3** | Needs Action |
| 6 | **AUS-01** (Austin, TX) | Expansion Ramp-Up | 25 | 87.82% | 5.60 | 56.54% | 4.92 | 4.62% | 82.02% | 68.1% | **0.0** | Needs Action |

![Depot Performance Scorecard](figures/02_depot_performance_scorecard.png)

---

## 3. Maintenance Turnaround (TAT) & Non-Value-Added (NVA) Waste

**Process Cycle Efficiency (PCE) is 70.8%**, meaning **29.2%** of total maintenance turnaround time is spent waiting in **Intake/Bay Queues** or **Parts/Spares Hold** rather than active technician diagnostics, repair, or AV sensor calibration.

| Workflow Stage | Classification | Mean (h) | Median (h) | P90 (h) | Corrective Mean (h) | Share of TAT |
|---|---|---:|---:|---:|---:|---:|
| Intake & Bay Queue | NVA Wait | 0.715 | 0.466 | 1.597 | 0.962 | **19.6%** |
| Diagnostics & Log Triage | Active Work | 0.594 | 0.401 | 1.282 | 0.770 | **16.3%** |
| Parts & Spares Wait | NVA Wait | 0.351 | 0.000 | 1.011 | 0.556 | **9.6%** |
| Active Repair / Swap | Active Work | 1.386 | 1.139 | 2.628 | 1.401 | **37.9%** |
| AV Sensor Calib & QA | Active Work | 0.607 | 0.468 | 1.201 | 0.663 | **16.6%** |

![MTTR and TAT Stage Decomposition](figures/03_mttr_tat_stage_decomposition.png)

---

## 4. Vehicle Downtime Pareto (AV Subsystems) & Hardware Generation

| Subsystem | Type | Work Orders | Downtime (h) | Avg TAT (h) | P90 TAT (h) | Share % | Cumulative % |
|---|---|---:|---:|---:|---:|---:|---:|
| Scheduled Preventive Maintenance (PM) | Scheduled PM | 2,721 | 6,904.8 | 2.54 | 3.74 | 26.7% | 26.7% |
| Sensor & Calibration (LiDAR/Camera/Radar) | Unscheduled Corrective | 1,139 | 5,590.4 | 4.91 | 8.05 | 21.6% | 48.4% |
| HV Battery & Charging / Thermal | Unscheduled Corrective | 668 | 4,203.7 | 6.29 | 10.84 | 16.3% | 64.7% |
| Chassis, Brakes & Tires | Unscheduled Corrective | 721 | 3,541.7 | 4.91 | 8.36 | 13.7% | 78.4% |
| Compute & AV Stack Software | Unscheduled Corrective | 784 | 3,057.1 | 3.90 | 6.27 | 11.8% | 90.2% |
| Doors, Cabin & Cleaning | Unscheduled Corrective | 653 | 1,401.0 | 2.15 | 3.55 | 5.4% | 95.7% |
| Connectivity & Teleoperations | Unscheduled Corrective | 381 | 1,122.1 | 2.95 | 4.77 | 4.3% | 100.0% |

**Hardware Generation Comparison (`Gen-3.1` vs. `Gen-3.2`):** `Gen-3.2` delivers **90.03%** readiness vs. **89.10%** for `Gen-3.1`, with **0.32** vs. **0.43** faults per 1,000 revenue km and **3.90h** vs. **4.65h** corrective MTTR (difference `0.75h`, Welch's *t* = `9.34`, *p* = `1.61e-20`).

![Subsystem Downtime Pareto](figures/04_downtime_pareto_subsystems.png)

---

## 5. On-Time Dispatch Performance & Delay Root Causes

| Root Cause | Delayed / Missed Events | Late | Missed | Share % | Avg Delay (min) |
|---|---:|---:|---:|---:|---:|
| Late Return from Maintenance | 3,697 | 3,275 | 422 | **27.3%** | 24.2 |
| Pre-Trip Sensor Calibration Fail | 3,317 | 2,983 | 334 | **24.5%** | 23.5 |
| Charging Queue Delay | 3,050 | 2,773 | 277 | **22.5%** | 23.0 |
| Bay/Staging Congestion | 1,972 | 1,776 | 196 | **14.5%** | 23.2 |
| Software OTA Hold | 1,527 | 1,365 | 162 | **11.3%** | 23.3 |

![On-Time Dispatch and Root Causes](figures/05_ontime_dispatch_root_causes.png)

---

## 6. Counterfactual Depot Optimization Scenarios (300-Iter Bootstrap 95% CIs)

All scenarios apply non-overlapping multiplicative survival factors, cap active diagnostic/calibration reductions at a 35% physical work floor, and propagate downtime reductions directly into vehicle readiness and post-maintenance dispatch clearance.

| Scenario (Scope) | Projected Readiness | Readiness Lift (95% CI) | Corrective MTTR | On-Time Dispatch | Annualized Hrs Unlocked (95% CI) | Equiv. Ready AVs |
|---|---:|---:|---:|---:|---:|---:|
| Baseline (Network) | 89.52% | — | 4.35 h | 88.29% | — | — |
| Conservative (Network) | 90.00% | +0.48 pp [0.44, 0.51] | 3.83 h (-11.9%) | 89.71% | 8,334 [7,785, 8,939] | +1.0 |
| **Base — Recommended (Network)** | **90.42%** | **+0.89 pp [0.83, 0.96]** | **3.31 h (-23.8%)** | **90.96%** | **15,643 [14,621, 16,772]** | **+1.8** |
| Ambitious (Network) | 90.81% | +1.28 pp [1.20, 1.37] | 2.87 h (-34.0%) | 92.13% | 22,457 [21,012, 24,065] | +2.6 |
| Base — Lagging 3 Depots Only (`AUS-01, LAS-02, SEA-01`) | 90.04% | +0.52 pp [0.43, 0.61] | 3.70 h (-14.9%) | 89.79% | 9,103 [7,609, 10,605] | +1.0 |

![Optimization Scenarios Impact](figures/06_optimization_scenarios_impact.png)

---

## 7. Prioritized Operational Recommendations

1. **Eliminate Spares & Bay Queuing at `LAS-02` and `AUS-01` (Immediate, 0–60 days):** Pre-position critical LiDAR/camera modules, HV thermal valves, and brake/tire kits using reorder points tuned to each depot's fault rate. Introduce a fast-track triage lane separating <2h cabin/sensor jobs from multi-hour bay repairs.
2. **Automate Pre-Trip & Post-Repair Sensor Calibration at `SFO-01` and `SEA-01` (60–120 days):** Deploy standardized multi-sensor calibration rigs and automated wet-weather lens/enclosure diagnostics to cut `calibration_qa_hrs` and suppress Morning Peak sensor-fail dispatch delays.
3. **Smart Charger Orchestration at `LAS-01` and `LAS-02` (30–90 days):** Shift non-urgent midday/overnight top-offs away from the 15:00–20:00 Evening Peak window using state-of-charge (SoC)-aware dispatch scheduling to protect on-time pull-outs without immediate capex for extra DC fast chargers.
4. **Proactive Telemetry & Hardware Fleet Balancing:** Replicate `FCS-01`'s preventive checklist and diagnostic playbooks at ramp-up depots, and monitor `Gen-3.1` vs. `Gen-3.2` failure modes to target firmware/OTA fixes at high-frequency subsystems.

---

## 8. Real-World California Regulatory Benchmark (CA CPUC & CA DMV — Zoox vs. Waymo)

To anchor the simulated internal depot dashboard against real autonomous mobility filings, this project integrates two public California datasets under `data/external/` and SQLite views (`v_ca_dmv_zoox_vs_waymo`, `v_ca_cpuc_operator_summary`):
- **CA CPUC Deployment Program (via Our World in Data):** `2022-03 to 2026-09` (**55 months**). Latest month `2026-09` reached **10.42M passenger-miles** (16.77M passenger-km), scaling **52.8×** since Sep 2023 *(first full unrestricted month; `102.1×` vs. partial Aug 2023; note `2025-06` MoM dip of `−32.7%` from `4.08M` to `2.74M mi`)*. *Scope: Deployment program only (Waymo + Cruise through Oct 2023; Waymo only after). Pilot operators like Zoox are excluded from CPUC Deployment totals.*
- **CA DMV Annual Testing & Disengagement Filings (2021–2024):** Zoox grew drivered test mileage **+34.0% YoY** to **951,871 miles** in 2024 and scaled driverless public-road miles **+235.6% YoY** (`6 → 18` AVs, **37,804 mi**). *Note: Zoox's testing MPI dropped **`−84.2%`** YoY (`177,602 → 27,996 mi`, `n = 4 → 34` disengagements) as drivered volume and ODD complexity expanded.*

| Year | Operator | Drivered Miles | Disengagements | MPI (mi) | Driverless Miles | Driverless AVs | Permit Scope |
|---:|---|---:|---:|---:|---:|---:|---|
| 2021 | **Waymo** | 2,325,188 | 292 | 7,963.0 | 0 | 0 | Testing (Drivered) |
| 2021 | **Zoox** | 155,125 | 21 | 7,386.9 | 0 | 0 | Testing (Drivered) |
| 2022 | **Waymo** | 1,822,236 | 161 | 11,318.2 | 51,639 | 317 | Testing (Drivered + Driverless) |
| 2022 | **Zoox** | 554,807 | 31 | 17,897.0 | 0 | 0 | Testing (Drivered) |
| 2023 | **Waymo** | 3,669,962 | 212 | 17,311.1 | 1,188,930 | 790 | Testing (Drivered + Driverless) |
| 2023 | **Zoox** | 710,409 | 4 | 177,602.2 | 11,263 | 6 | Testing (Drivered + Driverless) |
| 2024 | **Waymo** | 2,389,565 | 114 | 20,961.1 | 516,572 | 1,080 | Testing (excl. Commercial Deployment) |
| 2024 | **Zoox** | 951,871 | 34 | 27,996.2 | 37,804 | 18 | Testing (Drivered + Driverless) |

> **DMV Methodological Caveat:** CA DMV explicitly warns that raw Miles Per Disengagement (MPI) is NOT a direct safety leaderboard across operators. Companies operate in different Operational Design Domains (e.g., dense downtown SF vs. structured test routes), apply different internal safety-driver takeover thresholds, and exclude commercial Deployment miles from Testing Permit filings.

![CA Regulatory Benchmark Zoox vs Waymo](figures/07_ca_regulatory_benchmark_zoox_waymo.png)

---

## 9. Statistical Process Control (SPC), Methodological Caveats & Operational Control Plan

### A. 26-Week XmR & `p-chart` Control Limits (Network Rollup)
- **Readiness % (`XmR`):** `CL = 89.53%`, `MR-bar = 0.19%`, `LCL = 89.02%`, `UCL = 90.04%` (`0` out-of-control signals).
- **Corrective MTTR (`XmR`):** `CL = 4.33 h`, `MR-bar = 0.17 h`, `LCL = 3.87 h`, `UCL = 4.79 h` (`1` high signal: `2026-06-15` at `4.87 h`).
- **Downtime % (`XmR`):** `CL = 2.98%`, `MR-bar = 0.21%`, `LCL = 2.43%`, `UCL = 3.53%` (`0` signals).
- **On-Time Dispatch % (`p-chart`, avg `n ≈ 4,455/wk`):** `p-bar = 88.29%`, `LCL = 86.84%`, `UCL = 89.74%` (`4` signals: `2026-08-10` `86.22%` low; `2026-10-26`, `2026-11-09`, `2026-11-16` high up to `90.20%`).

### B. Analytical & Domain Caveats (Honest Disclosure)
- **Target-Anchored RAG vs. `N=6` Min-Max:** Relative min-max assigns `AUS-01 = 0.0` despite `87.82%` 180d readiness and **`+3.31 pp` ramp-up recovery** (`86.03%` W1 → `89.34%` W26; `88.86%` last 30d). See [`deliverables/Depot_Readiness_Scorecard_and_Model.xlsx`](../deliverables/Depot_Readiness_Scorecard_and_Model.xlsx) for target-anchored 3-tier RAG (`AUS-01 = 68.6`, `YELLOW`).
- **`Gen-3.1` vs. `Gen-3.2` Depot-Mix Confounding:** `58.9%` (`0.444 h`) of the raw `0.754 h` MTTR gap reflects depot assignment (`Gen-3.2` concentrated in `FCS-01`/`LAS-02`). Production evaluation should use depot-fixed-effects regression.
- **Stylized Queue Parameters:** Simulated `bay_saturation_pct` (`5.3%–24.7%`) and Gamma `intake_queue_hrs` represent stylized depot queues rather than peak-hour M/M/c congestion.

### C. Operational Control Plan & Safety-First Guardrails
Full 11-row RACI matrix lives in Sheet 4 of the Excel Scorecard and the 4-part domicile playbook ([SOP-01](../playbooks/01_preshift_maintenance_release_sop.md) · [RCA-01](../playbooks/02_rca_5whys_fishbone_late_maintenance.md) · [FMEA-01](../playbooks/03_domicile_launch_fmea_aus01.md) · [SPEC-04](../playbooks/04_jira_cmms_intake_spec.md)):

| KPI / Guardrail | Target | Yellow / Red Trigger | SPC Rule | Owner (R) / (A) | Escalation Playbook |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **Vehicle Readiness %** | `≥ 88.0%` | `85–87.9%` / `< 85%` | XmR (Rule 1 & 2) | Shift Lead / Ops Mgr | Rebalance standby AVs; open `<2h` fast-track lane. |
| **Corrective MTTR** | `≤ 4.5 h` | `4.51–5.5h` / `> 5.5h` | XmR + P90 Tail | Maint Lead / Svc Eng | 5-Whys on top 5 `>8h` WOs; audit spares kits. |
| **Total Downtime %** | `≤ 4.5%` | `4.51–5.5%` / `> 5.5%` | XmR (Unsched + PM) | Ops Analyst / Ops Mgr | Audit PM overlap & subsystem Pareto. |
| **On-Time Dispatch %** | `≥ 94.0%` | `88–93.9%` / `< 88%` | Variable-`n` `p-chart` | Dispatch Ctrl / Ops Mgr | Enforce SoC-aware Evening Peak charger queue. |
| **Safety Escape Rate** | **`0.0%`** | Stop / `≥ 1` event | Zero-Tolerance Gate | QA Safety / VP Ops | **STOP-WORK**, stand down pod, freeze fast-track. |
| **FTR Sensor Calib Pass** | `≥ 97.0%` | `94–96.9%` / `< 94%` | Weekly `p-chart` | Calib Lead / HW Lead | Freeze calib time cuts; verify rig soak floor (`35%`). |
| **HV / LOTO Sign-Off** | **`100%`** | Audit / `< 100%` | Mandatory CMMS Lock | HV Safety / EHS Dir | Hard-block `Close WO` until dual-badge photo attached. |

---

*Note: Depot telemetry, bay work orders, and dispatch logs (Sections 1–7, 9) are deterministically simulated (`seed=42`) to model internal autonomous mobility operations. California CPUC and CA DMV metrics (Section 8) are sourced from real public regulatory filings.*
