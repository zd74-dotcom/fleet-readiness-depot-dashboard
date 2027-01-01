# Should Austin expand from 25 to 50 autonomous vehicles?

<!-- results:start -->
**Hold Austin at 25 vehicles.** I modeled 200 vehicles across 6 simulated depots. Austin met 1 of 3 launch criteria over the last 30 days. Readiness was **89.06%** against an 88% minimum, mean corrective repair time was **5.005 hours** against a 4.5-hour maximum and on-time dispatch was **84.11%** against a 90% minimum.
<!-- results:end -->

[Interactive dashboard](https://zd74-dotcom.github.io/fleet-readiness-depot-dashboard/) · [Launch checklist](playbooks/03_domicile_launch_fmea_aus01.md) · [Excel scorecard](deliverables/Depot_Readiness_Scorecard_and_Model.xlsx) · [Decision report](reports/fleet_readiness_executive_report.md)

<!-- research:start -->
## Can trip counts predict fleet mileage?

In 2026 Q3, daily trips fell 4.3% and daily vehicle miles rose 17.0% versus 2026 Q2. Using the prior quarter’s mileage per trip, the plan was 6.07 million miles short with actual trips and 7.25 million miles short with estimated trips. **Test more frequent mileage updates alongside the current plan.**

[Explore the evidence](https://zd74-dotcom.github.io/fleet-readiness-depot-dashboard/dashboard/research.html) · [Read the research note](research/brief.md) · [Reproduce the analysis](research/README.md) · Retrieved 2027-01-01
<!-- research:end -->

![Austin launch decision, operating thresholds and paired scenarios](reports/figures/dashboard.png)

## What I built

I designed a synthetic fleet, traced vehicle availability to work orders in SQLite and built a release check that preserves every planned assignment. I tested the Austin expansion decision by replaying the same workload with extra staff, an additional bay and stocked parts, separately and together.

- **Dispatch.** A shift can start up to five minutes late and still count as on time. Cancellations and delays beyond 30 minutes count as missed. A vehicle can leave at clearance. The [SQL audit](sql/release_audit.sql) checks the actual departure against every open work order for that vehicle.
- **Capacity.** The [queue model](src/launch.py) samples full vehicle histories and tests eight options at each fleet size. Each pair shares a demand draw. Reported dollars are planning assumptions. Recovered hours indicate potential service availability.
- **Control.** The [shift handoff](playbooks/01_preshift_maintenance_release_sop.md), [root-cause review](playbooks/02_rca_5whys_fishbone_late_maintenance.md) and [ticket specification](playbooks/04_jira_cmms_intake_spec.md) translate the analysis into a proposed operating process.

## Explore or reproduce

For offline use, [download the repository](https://github.com/zd74-dotcom/fleet-readiness-depot-dashboard/archive/refs/heads/main.zip), extract it and open `dashboard/index.html`. All charts use local assets. For a clean rebuild, use Python 3.11 or 3.12 from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python src/run_pipeline.py
python -m pytest -q
sqlite3 -header data/processed/fleet_ops.sqlite < sql/release_audit.sql
```

The pipeline produces five simulated tables, a SQLite database, dashboard payloads, figures, a workbook and the written decision. The `--skip-simulate` flag reuses local CSV files. The [browser test](tests/browser.cjs) checks every tab, keyboard navigation and scenario controls at four widths. With Chrome and Node installed, run `npm install --no-save --no-package-lock playwright-core@1.52.0` and `CHROME_PATH="/path/to/chrome" CAPTURE=1 node tests/browser.cjs` to refresh the screenshot.

## Scope and sources

All vehicle, depot and shift records are synthetic. Operational thresholds, staffing, prices and escalation rules are case assumptions. These materials illustrate an analysis and cannot authorize vehicle release. The projected changes have not been tested in a real operation.

The California tab uses separate [public data files](data/external/) from [Our World in Data](https://ourworldindata.org/grapher/passenger-kilometers-traveled-self-driving-taxis) and the [California DMV](https://www.dmv.ca.gov/portal/vehicle-industry-services/autonomous-vehicles/). Passenger distance and permit testing miles describe different activities. They do not calibrate the simulated depots or establish safety performance. [MIT license for project code](LICENSE).
