# Analytical SQL Showcase

All queries below are stored in [`database/queries/analytics.sql`](../database/queries/analytics.sql) and can be executed directly in `psql` or **pgAdmin 4**.

| Query # | SQL Feature Demonstrated | Purpose |
| :--- | :--- | :--- |
| 1 | Multi-table `JOIN` / `LEFT JOIN` | Open ticket triage queue with category, building, location, reporter, and active staff |
| 2 | `GROUP BY` + `HAVING` + `FILTER` | Recurring issue hotspots with ≥ 2 reports |
| 3 | CTE + `RANK() OVER (PARTITION BY ...)` | Top issue categories ranked within each building |
| 4 | Window Function `LAG()` | Duration spent in each lifecycle stage per report |
| 5 | Correlated Subquery | Resolved reports taking longer than their category average |
| 6 | CTE + `DENSE_RANK()` | Maintenance staff workload & resolution leaderboard |
| 7 | Cumulative `SUM() OVER (ORDER BY ...)` | Monthly running total of submitted vs resolved issues |
| 8 | `EXPLAIN ANALYZE` | Index scan inspection over partial index `idx_reports_active_due_at` |
