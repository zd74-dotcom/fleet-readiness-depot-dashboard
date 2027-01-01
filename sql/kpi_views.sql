-- Fleet Readiness & Depot Performance Dashboard
-- Production-style SQL KPI views over normalized SQLite operational tables

DROP VIEW IF EXISTS v_depot_scorecard;
DROP VIEW IF EXISTS v_depot_readiness_utilization;
DROP VIEW IF EXISTS v_depot_mttr_tat;
DROP VIEW IF EXISTS v_depot_dispatch_performance;
DROP VIEW IF EXISTS v_subsystem_downtime_pareto;
DROP VIEW IF EXISTS v_ca_dmv_zoox_vs_waymo;
DROP VIEW IF EXISTS v_ca_cpuc_operator_summary;

-- 1. Readiness, Utilization & Downtime by Depot
CREATE VIEW v_depot_readiness_utilization AS
SELECT
    d.depot_id,
    d.depot_name,
    d.market,
    d.vehicle_count,
    d.maintenance_bays,
    d.dc_fast_chargers,
    COUNT(*) AS vehicle_days,
    ROUND(SUM(s.active_service_hrs + s.idle_ready_hrs) / SUM(24.0) * 100.0, 2) AS readiness_rate_pct,
    ROUND(AVG(s.pre_shift_ready) * 100.0, 2) AS pre_shift_ready_pct,
    -- Commercial operating window utilization (18h/day)
    ROUND(SUM(s.active_service_hrs) / (COUNT(*) * 18.0) * 100.0, 2) AS fleet_utilization_pct,
    -- Ready-fleet utilization (active service share of ready hours)
    ROUND(
        SUM(s.active_service_hrs) / NULLIF(SUM(s.active_service_hrs + s.idle_ready_hrs), 0) * 100.0,
        2
    ) AS ready_fleet_utilization_pct,
    ROUND(SUM(s.unscheduled_downtime_hrs + s.scheduled_pm_hrs), 2) AS total_downtime_hrs,
    ROUND(SUM(s.unscheduled_downtime_hrs), 2) AS unscheduled_downtime_hrs,
    ROUND(SUM(s.scheduled_pm_hrs), 2) AS scheduled_pm_hrs,
    ROUND(SUM(s.unscheduled_downtime_hrs + s.scheduled_pm_hrs) / SUM(24.0) * 100.0, 2) AS downtime_pct,
    ROUND(SUM(s.unscheduled_downtime_hrs) / SUM(24.0) * 100.0, 2) AS unscheduled_downtime_pct,
    ROUND(SUM(s.scheduled_pm_hrs) / SUM(24.0) * 100.0, 2) AS scheduled_pm_pct,
    ROUND(SUM(s.charging_turnaround_hrs), 2) AS charging_hrs,
    ROUND(AVG(s.active_service_hrs), 3) AS avg_active_hrs_per_day,
    ROUND(AVG(s.idle_ready_hrs), 3) AS avg_idle_ready_hrs_per_day,
    ROUND(AVG(s.charging_turnaround_hrs), 3) AS avg_charging_hrs_per_day,
    ROUND(AVG(s.unscheduled_downtime_hrs), 3) AS avg_unsched_downtime_hrs_per_day,
    ROUND(AVG(s.scheduled_pm_hrs), 3) AS avg_pm_hrs_per_day,
    ROUND(SUM(s.revenue_km), 1) AS total_revenue_km
FROM depots d
JOIN vehicle_daily_status s ON d.depot_id = s.depot_id
GROUP BY d.depot_id, d.depot_name, d.market, d.vehicle_count, d.maintenance_bays, d.dc_fast_chargers;

-- 2. MTTR & Maintenance Turnaround Time (TAT) by Depot
CREATE VIEW v_depot_mttr_tat AS
SELECT
    depot_id,
    COUNT(*) AS total_work_orders,
    SUM(CASE WHEN work_order_type = 'Unscheduled Corrective' THEN 1 ELSE 0 END) AS corrective_work_orders,
    SUM(CASE WHEN work_order_type = 'Scheduled PM' THEN 1 ELSE 0 END) AS pm_work_orders,
    -- Corrective MTTR (total end-to-end restoration time)
    ROUND(
        AVG(CASE WHEN work_order_type = 'Unscheduled Corrective' THEN total_tat_hrs END),
        3
    ) AS corrective_mttr_hrs,
    -- Corrective Active MTTR (value-added diagnostic + repair + calibration time)
    ROUND(
        AVG(CASE WHEN work_order_type = 'Unscheduled Corrective' THEN active_mttr_hrs END),
        3
    ) AS corrective_active_mttr_hrs,
    -- Overall Maintenance TAT (all work orders)
    ROUND(AVG(total_tat_hrs), 3) AS maint_tat_hrs,
    -- 5-stage decomposition (all work orders)
    ROUND(AVG(intake_queue_hrs), 3) AS avg_intake_queue_hrs,
    ROUND(AVG(diagnostics_hrs), 3) AS avg_diagnostics_hrs,
    ROUND(AVG(parts_wait_hrs), 3) AS avg_parts_wait_hrs,
    ROUND(AVG(active_repair_hrs), 3) AS avg_active_repair_hrs,
    ROUND(AVG(calibration_qa_hrs), 3) AS avg_calibration_qa_hrs,
    -- Process Cycle Efficiency (active work / total TAT)
    ROUND(SUM(active_mttr_hrs) / NULLIF(SUM(total_tat_hrs), 0) * 100.0, 2) AS pce_pct,
    ROUND(AVG(parts_delayed) * 100.0, 2) AS parts_delayed_wo_pct
FROM maintenance_work_orders
GROUP BY depot_id;

-- 3. On-Time Dispatch Performance by Depot
CREATE VIEW v_depot_dispatch_performance AS
SELECT
    depot_id,
    COUNT(*) AS total_dispatches,
    SUM(CASE WHEN status = 'On-Time' THEN 1 ELSE 0 END) AS ontime_dispatches,
    SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) AS late_dispatches,
    SUM(CASE WHEN status = 'Missed' THEN 1 ELSE 0 END) AS missed_dispatches,
    ROUND(AVG(CASE WHEN status = 'On-Time' THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS ontime_dispatch_pct,
    ROUND(AVG(CASE WHEN status = 'Late' THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS late_dispatch_pct,
    ROUND(AVG(CASE WHEN status = 'Missed' THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS missed_dispatch_pct,
    ROUND(AVG(dispatch_delay_mins), 2) AS avg_dispatch_delay_mins,
    ROUND(
        AVG(CASE WHEN status IN ('Late', 'Missed') THEN dispatch_delay_mins END),
        2
    ) AS avg_delayed_only_mins
FROM dispatch_logs
GROUP BY depot_id;

-- 4. Unified Depot Performance Scorecard
CREATE VIEW v_depot_scorecard AS
SELECT
    r.depot_id,
    r.depot_name,
    r.market,
    r.vehicle_count,
    r.maintenance_bays,
    r.dc_fast_chargers,
    r.readiness_rate_pct,
    r.pre_shift_ready_pct,
    r.fleet_utilization_pct,
    r.ready_fleet_utilization_pct,
    r.total_downtime_hrs,
    r.unscheduled_downtime_hrs,
    r.scheduled_pm_hrs,
    r.downtime_pct,
    m.total_work_orders,
    m.corrective_work_orders,
    m.corrective_mttr_hrs,
    m.corrective_active_mttr_hrs,
    m.maint_tat_hrs,
    m.pce_pct,
    m.parts_delayed_wo_pct,
    p.total_dispatches,
    p.ontime_dispatch_pct,
    p.late_dispatch_pct,
    p.missed_dispatch_pct,
    p.avg_dispatch_delay_mins
FROM v_depot_readiness_utilization r
JOIN v_depot_mttr_tat m ON r.depot_id = m.depot_id
JOIN v_depot_dispatch_performance p ON r.depot_id = p.depot_id;

-- 5. AV Subsystem Downtime Pareto View
CREATE VIEW v_subsystem_downtime_pareto AS
SELECT
    subsystem,
    subsystem_code,
    work_order_type,
    COUNT(*) AS work_order_count,
    ROUND(SUM(total_tat_hrs), 2) AS total_downtime_hrs,
    ROUND(SUM(active_mttr_hrs), 2) AS total_active_work_hrs,
    ROUND(SUM(nva_wait_hrs), 2) AS total_nva_wait_hrs,
    ROUND(AVG(total_tat_hrs), 3) AS avg_tat_hrs,
    ROUND(
        SUM(total_tat_hrs) / NULLIF((SELECT SUM(total_tat_hrs) FROM maintenance_work_orders), 0) * 100.0,
        2
    ) AS downtime_share_pct
FROM maintenance_work_orders
GROUP BY subsystem, subsystem_code, work_order_type
ORDER BY total_downtime_hrs DESC;

-- 6. Real CA DMV Annual Testing & Disengagement Benchmark (Zoox vs. Waymo)
CREATE VIEW v_ca_dmv_zoox_vs_waymo AS
SELECT
    report_year,
    reporting_period,
    operator_short,
    operator,
    drivered_miles,
    disengagements,
    ROUND(CAST(drivered_miles AS REAL) / NULLIF(disengagements, 0), 1) AS miles_per_disengagement,
    driverless_miles,
    drivered_miles + driverless_miles AS total_testing_miles,
    driverless_vehicles,
    permit_scope
FROM ca_dmv_annual_testing
ORDER BY report_year ASC, operator_short ASC;

-- 7. Real CA CPUC Deployment Program Monthly Summary (via Our World in Data)
CREATE VIEW v_ca_cpuc_operator_summary AS
SELECT
    entity,
    COUNT(*) AS active_months,
    MIN(month_date) AS first_month,
    MAX(month_date) AS latest_month,
    ROUND(SUM(passenger_km), 1) AS cumulative_passenger_km,
    ROUND(SUM(passenger_miles), 1) AS cumulative_passenger_miles,
    ROUND(MAX(passenger_km), 1) AS peak_month_passenger_km,
    ROUND(MAX(passenger_miles), 1) AS peak_month_passenger_miles,
    ROUND(AVG(passenger_miles), 1) AS avg_month_passenger_miles
FROM ca_cpuc_monthly_pkm
GROUP BY entity;

-- The original scheduled vehicle stays on the log even when it misses a shift.
-- Half-open intervals permit departure exactly at clearance.
DROP VIEW IF EXISTS v_release_conflicts;
CREATE VIEW v_release_conflicts AS
SELECT d.dispatch_id, d.vehicle_id, d.actual_dispatch_at,
       w.work_order_id, w.opened_at, w.cleared_at
FROM dispatch_logs d JOIN maintenance_work_orders w
  ON d.vehicle_id = w.vehicle_id
 AND d.actual_dispatch_at >= w.opened_at AND d.actual_dispatch_at < w.cleared_at;

DROP VIEW IF EXISTS v_status_conflicts;
CREATE VIEW v_status_conflicts AS
SELECT * FROM dispatch_logs
WHERE (status = 'Missed') <> (actual_dispatch_at IS NULL)
   OR (dispatch_delay_mins IS NULL) <> (actual_dispatch_at IS NULL)
   OR (cancelled = 1 OR available_at > datetime(scheduled_dispatch_at,'+30 minutes')) <> (status = 'Missed')
   OR actual_dispatch_at <> available_at
   OR actual_dispatch_at < retest_until
   OR actual_dispatch_at < proposed_dispatch_at
   OR (actual_dispatch_at IS NOT NULL AND
       status <> CASE WHEN actual_dispatch_at <= datetime(scheduled_dispatch_at,'+5 minutes')
           THEN 'On-Time' ELSE 'Late' END)
   OR ABS(dispatch_delay_mins - (strftime('%s',actual_dispatch_at)
              - strftime('%s',scheduled_dispatch_at)) / 60.0) > 0.0001;
