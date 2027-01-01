# Fleet Readiness & Depot Performance Dashboard

An end-to-end **Autonomous Mobility Fleet Operations** analytics, SQL warehouse, and interactive What-If optimization portfolio project modeled after real-world robotaxi depot operations (purpose-built EV/AV fleet, LiDAR/camera calibration bays, DC fast-charging turnaround, and shift-based pull-outs).

Built on a **deterministically simulated (`seed=42`) 200-vehicle, 6-depot, 180-day fleet dataset**:
- **36,000** daily vehicle-state records (`vehicle_daily_status.csv` — exact `24.000000h` daily conservation, max error `7.11e-15` h)
- **7,067** 5-stage maintenance work orders (`maintenance_work_orders.csv` — exact stage TAT conservation, max error `3.55e-15` h)
- **115,840** shift-level dispatch assignments (`dispatch_logs.csv`)
- **Normalized SQLite Warehouse** (`data/processed/fleet_ops.sqlite`) powered by 7 production-style SQL KPI & regulatory views (`sql/kpi_views.sql`)
- **Real California Regulatory Benchmark (`data/external/`):**
  - Live **CA CPUC** Deployment Program monthly passenger-distance CSV via Our World in Data (`2022-03` → `2026-09`, **55 months**)
  - Official **CA DMV** Annual Autonomous Vehicle Testing & Disengagement filings (`2021–2024`, **Zoox vs. Waymo**)

> **Why Simulated Data?** Public Kaggle datasets lack reconciled autonomous-vehicle depot telemetry (pre-trip sensor calibration gates, 5-stage bay turnaround times, DC fast-charging windows, and shift dispatch pull-outs). This generator simulates every table from shared vehicle-level maintenance intervals so every cross-table KPI reconciles mathematically.

---

## Headline KPIs (Full 180-Day Window: Jun 1 – Nov 27, 2026)

| KPI | Network Actual | Target | Key Finding |
|---|---:|---:|---|
| **Vehicle Readiness Rate** | **89.52%** | ≥ 88.0% | Pre-shift 06:00 gate readiness: **93.01%** |
| **Mean Time to Repair (Corrective MTTR)** | **4.35 h** | ≤ 4.5 h | Median `3.73h` · **P90 tail `7.72h`** · Active-only `2.83h` |
| **Fleet Utilization Rate (18h Window)** | **67.55%** | ≥ 68.0% | Ready-fleet utilization: **56.59%** (`LAS-01` peaks at `77.73%`) |
| **Maintenance Turnaround Time (TAT)** | **3.65 h** | ≤ 4.0 h | **PCE: 70.8%** — **29.2%** of TAT is NVA queue & parts wait |
| **Total Vehicle Downtime** | **25,774.6 h (2.98%)** | ≤ 4.5% | Unscheduled `2.19%` + Scheduled PM `0.79%` (`21.5h/AV/mo`) |
| **On-Time Dispatch Rate** | **88.29%** | ≥ 94.0% | Late `10.51%` · Missed `1.20%` · Top cause: **Late Return from Maint (`27.3%`)** |
| **Depot Performance Spread** | **3.97 pp** readiness | — | **`FCS-01` (`91.79%`, Score `92.7`)** vs. **`AUS-01` (`87.82%`, Score `0.0`)** (*p* < 0.001) |

### Base Optimization Scenario (Recommended Levers, All 6 Depots)
- **Readiness Rate:** `89.52% → 90.42%` (**+0.89 pp**, 95% CI `[0.83, 0.96]`)
- **Corrective MTTR:** `4.35 h → 3.31 h` (**-23.8%**)
- **On-Time Dispatch:** `88.29% → 90.96%` (**+2.66 pp**; Ambitious reaches **92.13%** — physical charger/staging levers only)
- **Annualized Fleet-Hours Unlocked:** **15,643 hrs/yr** (**+1.8 full-day 24h AV equivalents**; 95% CI `[14,621, 16,772]`)

![Depot Performance Scorecard](reports/figures/02_depot_performance_scorecard.png)
![MTTR and TAT Stage Decomposition](reports/figures/03_mttr_tat_stage_decomposition.png)
![CA Regulatory Benchmark Zoox vs Waymo](reports/figures/07_ca_regulatory_benchmark_zoox_waymo.png)

---

## Relevance to Autonomous Mobility Fleet Operations (e.g., Zoox)

| Fleet Ops Responsibility | How This Project Addresses It |
|---|---|
| **Fleet Readiness & Uptime** | Tracks 24h conserved vehicle readiness, pre-shift sensor/battery gate pass rate, unscheduled vs. PM downtime %, and subsystem Pareto (80/20) drivers |
| **Maintenance Efficiency & Bay Throughput** | Decomposes 5-stage TAT (`Intake Queue` → `Diagnostics` → `Parts Wait` → `Active Repair` → `AV Sensor Calib & QA`), PCE %, P50/P90 repair tails, and bay saturation |
| **Depot Execution & Commercial Dispatch** | Benchmarks 6 depots across a weighted Composite Index (0–100), tracks Shift × Depot on-time pull-outs, charger saturation, and quantifies root causes (`Late Return`, `Sensor Calib Fail`, `Charging Queue`) |
| **Data-Driven Improvement** | Runs bootstrap counterfactual optimization scenarios comparing network-wide vs. lagging-depot interventions (`AUS-01`, `LAS-02`, `SEA-01`) with live browser What-If sliders |

---

## Project Structure

```text
fleet-readiness-depot-dashboard/
├── .github/workflows/
│   └── ci.yml                # GitHub Actions CI (syntax, Excel rebuild & pytest)
├── data/
│   ├── external/             # Real CA DMV & OWID/CA CPUC CSVs + metadata
│   ├── raw/                  # 5 reconciled simulated CSV tables (gitignored)
│   └── processed/            # fleet_ops.sqlite (gitignored) + dashboard_data.json
├── sql/
│   └── kpi_views.sql         # 7 SQL KPI & regulatory views (5 depot + 2 CA CPUC/DMV)
├── src/
│   ├── config.py             # Depots, AV subsystems, shifts, targets & scenario presets
│   ├── simulate_fleet_data.py# Deterministic AV fleet simulator with interval clipping
│   ├── fetch_regulatory_data.py # Downloads/builds CA CPUC & CA DMV external datasets
│   ├── regulatory_benchmark.py  # CA CPUC & CA DMV benchmark calculations & caveats
│   ├── database.py           # SQLite warehouse loader & index/view builder
│   ├── analytics.py          # Multi-window KPI engine, t-tests & JSON/JS export
│   ├── simulator_model.py    # Bootstrap counterfactual optimization engine
│   ├── build_excel_scorecard.py # Stdlib-only OOXML Excel/Sheets scorecard generator
│   ├── charts.py             # 7 publication-quality 200-DPI PNG charts
│   ├── report_generator.py   # Auto-populated executive Markdown report
│   └── run_pipeline.py       # Single CLI entrypoint (+ bundles offline plotly.min.js)
├── deliverables/
│   └── Depot_Readiness_Scorecard_and_Model.xlsx  # 4-tab RAG scorecard, simulator, SPC & RACI
├── playbooks/                # 4 operational docs (SOP-01, RCA-01, FMEA-01, SPEC-04)
├── dashboard/
│   ├── index.html            # 6-tab interactive offline dashboard (zero CDN)
│   ├── styles.css
│   ├── app.js
│   ├── data/                 # dashboard_data.json & dashboard_data.js
│   └── vendor/plotly.min.js  # Bundled locally for file:// offline usage
├── reports/
│   ├── fleet_readiness_executive_report.md  # Includes Sep '23 52.8× CPUC anchor & Sec 9 SPC
│   └── figures/              # 01_*.png .. 07_*.png
├── tests/
│   └── test_pipeline.py      # 9 automated integrity, SQL, regulatory & simulator tests
├── .gitignore
├── .nojekyll                 # Clean GitHub Pages static serving
├── index.html                # Root GitHub Pages redirect -> dashboard/
├── LICENSE
├── README.md
└── requirements.txt
```

---

## Quickstart

```bash
# 1. Install dependencies (if needed)
pip install -r requirements.txt

# 2. Run the full end-to-end pipeline (simulate -> SQLite -> analytics -> charts -> report)
MPLCONFIGDIR=/tmp/matplotlib python3 src/run_pipeline.py

# Or re-run analytics/charts/report on existing raw CSVs
MPLCONFIGDIR=/tmp/matplotlib python3 src/run_pipeline.py --skip-simulate

# 3. Rebuild the Excel / Google Sheets operational workbook (stdlib only)
python3 src/build_excel_scorecard.py

# 4. Run automated verification tests
pytest -v tests/test_pipeline.py

# 5. Launch the interactive 6-tab dashboard locally (or open dashboard/index.html directly)
python3 -m http.server 8060 --directory dashboard
```

---

## Deliverables

1. **Interactive 6-Tab Dashboard (`dashboard/index.html`):** Live URL once GitHub Pages is enabled on `main` / `/ (root)`: `https://zd74-dotcom.github.io/fleet-readiness-depot-dashboard/`
   - **Global Filter Bar:** Switch instantly between `All 6 Depots` or any individual depot, and across `Full 180 Days`, `Last 90 Days`, or `Last 30 Days`.
   - **Executive Fleet Overview:** 7 KPI cards vs. SLA targets, weekly readiness/utilization trajectory (overall or depot comparison), 24h fleet-state allocation, and `Gen-3.1` vs. `Gen-3.2` reliability analysis.
   - **Depot Performance:** Sortable scorecard table, normalized KPI heatmap, radar comparison, Bay Saturation vs. TAT & Charger Saturation vs. On-Time Dispatch scatter plots.
   - **MTTR & Turnaround (TAT):** Clickable 5-stage SVG maintenance swimlane with inspector, Corrective MTTR stage stack by depot, and P50/Mean/P90 repair-tail chart.
   - **Downtime & Dispatch:** AV subsystem downtime Pareto (80/20), Unscheduled vs. PM split, Shift × Depot On-Time Dispatch heatmap, and delay root-cause mix.
   - **Optimization & What-If Simulator:** 4 live sliders, scope toggle (`All 6` vs. `Lagging 3`), scenario presets, recovered-hours waterfall, and depot-level readiness lift chart.
   - **CA Regulatory Benchmark (Real Data — Tab 6):** Real downloaded CA CPUC monthly commercial scaling (`52.8×` since full-month Sep 2023; `102.1×` vs. partial Aug 2023), CA DMV Zoox vs. Waymo testing & MPI comparison (2021–2024), DMV caveat callout, and operational bridge connecting regulatory metrics to Tabs 1–5.
2. **Excel / Google Sheets Operational Workbook:** [deliverables/Depot_Readiness_Scorecard_and_Model.xlsx](deliverables/Depot_Readiness_Scorecard_and_Model.xlsx) (4 sheets: target-anchored RAG scorecard, live 4-lever simulator with exact Python parity, 26-week XmR SPC log, and 11-row Safety-First Control Plan/RACI).
3. **Domicile Launch Playbook (`playbooks/`):** [SOP-01 Pre-Shift & HV/LOTO Release](playbooks/01_preshift_maintenance_release_sop.md) · [RCA-01 5-Whys & Fishbone](playbooks/02_rca_5whys_fishbone_late_maintenance.md) · [FMEA-01 AUS-01 Scaling](playbooks/03_domicile_launch_fmea_aus01.md) · [SPEC-04 Jira/CMMS Intake Spec](playbooks/04_jira_cmms_intake_spec.md)
4. **Executive Report (with Sec. 9 SPC & Caveats):** [reports/fleet_readiness_executive_report.md](reports/fleet_readiness_executive_report.md)
5. **Static Charts:** 7 high-DPI PNG figures under `reports/figures/` (including `07_ca_regulatory_benchmark_zoox_waymo.png`).
6. **SQL Warehouse Views:** [sql/kpi_views.sql](sql/kpi_views.sql) (5 depot KPI views + 2 CA regulatory views).

---

## Dataset Provenance & License

- **Code, Playbooks & Workbook License:** Released under the [MIT License](LICENSE).
- **Simulated Internal Depot Telemetry:** Depot status, 5-stage maintenance work orders, and dispatch assignments (`data/raw/`, gitignored) are deterministically simulated (`seed=42`) to model autonomous mobility operations where no public reconciled depot dataset exists. They make no empirical claims about any specific operator's internal fleet.
- **Real Public Regulatory Filings (`data/external/`):**
  - **CA CPUC Deployment Program** via [Our World in Data](https://ourworldindata.org/grapher/passenger-kilometers-traveled-self-driving-taxis) (`2022-03` → `2026-09`, `55` months).
  - **CA DMV Annual Autonomous Vehicle Disengagement Reports (`2021–2024`)** via [California DMV AV Portal](https://www.dmv.ca.gov/portal/vehicle-industry-services/autonomous-vehicles/). Raw MPI is explicitly NOT a direct safety leaderboard across operators.
