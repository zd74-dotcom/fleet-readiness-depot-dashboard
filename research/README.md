# Fleet mileage research

[Current decision](brief.md) · [Results](results.json) · [Study code](study.py) · [Open work](https://github.com/zd74-dotcom/fleet-readiness-depot-dashboard/issues) · [Merged changes](https://github.com/zd74-dotcom/fleet-readiness-depot-dashboard/pulls?q=is%3Apr+is%3Amerged)

## Review cadence and evidence

**Quarterly** • Review after the next [CPUC quarterly reporting](https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting) release. [First follow-up](https://github.com/zd74-dotcom/fleet-readiness-depot-dashboard/issues/3).

- Read six consecutive Waymo deployment archives, currently around 260 MB combined. Only the small public driverless monthly tables are read from memory. Retain whole trips and hundredths of miles. Recheck the filing ID, three months per quarter and period-mile reconciliation each time.
- Detect a changed archive name or operator format before changing the parser. A changed ZEV mix requires a new reconciliation rule. Treat missing or redacted values as unavailable.
- Backtest five quarter transitions and 15 monthly estimates. Each new quarter is also scored against the previous snapshot’s frozen rate. Record corrections separately and retain the original evidence.
- The monthly rule presumes local mileage access. A depot team would need to demonstrate improved maintenance planning with real odometers before resourcing changes. Keep Austin’s simulated launch review independent.
- Assess planning performance at estimated trips first. Use prior-month daily trips and the number of calendar days ahead. Compare with actual-trip inputs only to separate volume errors from mileage errors.

## Reproduce the published decision

From the repository root, use Python 3.12. The research check needs no API key, network or raw downloads. It checks the snapshot chain, revalidates observations and compares the result, note, dashboard and README with their stored versions.

```sh
python -m research check
```

Use `python -m research build` to render again after editing the model or the [page template](page.html). Rebuild the original project and run its full tests with the [project instructions](../README.md). Existing pull request CI runs the evidence tests after the rebuild and exercises the interactive view offline at four widths.

## Make the next update

Start with the issue for the next release. State the decision, evidence date, fixed assumptions, outcome measure and what would cause the recommendation to change. Source acquisition is manual. Only `refresh` fetches a new public research snapshot.

```sh
git switch main
git pull --ff-only origin main
git switch -c "research/mileage-$(date -u +%Y%m%d)"
python -m research refresh
python -m research check
git status --short
git diff -- README.md research/brief.md
```

The refresh requires Git, curl and a clean research branch. The [collector](source.py) accepts specified public endpoints. A changed window creates a new numbered [snapshot](snapshots/) with the UTC retrieval date, response byte counts, response SHA-256 digests and parent snapshot digest. The filename includes the normalized snapshot digest. Live sources may revise their contents. The saved observations allow replay after a revision. A digest records integrity, while the URLs establish provenance.

**No change.** Record the UTC check and unchanged coverage in the issue. Leave the evidence and published date alone. If a source check fails, retain the last verified release and investigate upstream changes before editing validation rules.

**New evidence.** Review every new, revised and retired key. The note compares the last two snapshots with the current analysis method. For the exact historical decision, open the original merge commit. Never overwrite an earlier snapshot. Run the project tests, then stage only reviewed outputs.

```sh
git add research/snapshots research/results.json research/brief.md dashboard/research.html README.md
git diff --cached --check
git diff --cached --stat
git commit -m "Refresh deployment mileage evidence and review the decision"
git push -u origin HEAD
```

## Merge and publish

1. Open a pull request to `main` and link the issue. Record the source period, changes, before-and-after metrics, caveats and next test. Separate observed results, simulated scenarios and outcomes still awaiting a pilot.
2. Check the exact head commit, passing CI and current base. Resolve any drift on the branch, rerun the checks and merge with a merge commit. Preserve the evidence commit, review and CI run. Avoid direct changes to `main` and force pushes.
3. Publish the tested static files from the merged tree to the existing `gh-pages` branch using a regular commit. Preserve `.nojekyll`, `LICENSE`, the landing page, `dashboard/` and `deliverables/`. Confirm the [live study](https://zd74-dotcom.github.io/fleet-readiness-depot-dashboard/dashboard/research.html) matches the merged file.
4. Record the decision and next review in Issues. If a release needs correction, publish a reviewed follow-up or revert through a new branch. Leave source evidence and revision history available.
