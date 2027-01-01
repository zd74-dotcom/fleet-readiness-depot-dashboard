-- Run after src/run_pipeline.py with sqlite3 -header data/processed/fleet_ops.sqlite
SELECT COUNT(*) AS scheduled, COUNT(actual_dispatch_at) AS departed,
       SUM(status = 'On-Time') AS on_time, SUM(status = 'Late') AS late,
       SUM(status = 'Missed') AS missed, SUM(maintenance_hold) AS proposed_in_shop,
       (SELECT COUNT(*) FROM v_release_conflicts) AS departures_in_shop,
       (SELECT COUNT(*) FROM v_status_conflicts) AS inconsistent_status
FROM dispatch_logs;

SELECT depot_id, COUNT(*) AS held, SUM(status = 'Missed') AS missed,
       SUM(status = 'Late') AS late, SUM(status = 'On-Time') AS released_in_grace
FROM dispatch_logs WHERE maintenance_hold = 1 AND cancelled = 0 GROUP BY depot_id;
SELECT * FROM v_release_conflicts LIMIT 10;
SELECT * FROM v_status_conflicts LIMIT 10;
