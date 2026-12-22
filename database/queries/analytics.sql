-- CampusFix Analytical SQL Showcase
-- Demonstrates JOINs, GROUP BY + HAVING, Subqueries, CTEs, Window Functions,
-- and index-friendly queries over the normalized PostgreSQL schema.

-- 1. Multi-table JOIN: Full open ticket queue ordered by priority & age
SELECT
    r.report_code,
    r.title,
    c.name_en AS category,
    b.name AS building,
    l.room_code,
    r.severity,
    r.priority_score,
    r.status,
    rep.full_name AS reporter,
    COALESCE(staff.full_name, 'Unassigned') AS assigned_staff,
    r.due_at
FROM reports r
JOIN issue_categories c ON c.id = r.category_id
JOIN buildings b ON b.id = r.building_id
JOIN locations l ON l.id = r.location_id
JOIN users rep ON rep.id = r.reporter_id
LEFT JOIN report_assignments ra ON ra.report_id = r.id AND ra.is_active = TRUE
LEFT JOIN users staff ON staff.id = ra.assigned_to_user_id
WHERE r.status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
ORDER BY r.priority_score DESC, r.created_at ASC;

-- 2. GROUP BY + HAVING: Hotspot locations with recurring issues (>= 2 non-cancelled reports)
SELECT
    b.name AS building_name,
    l.room_code,
    l.label,
    c.name_en AS category,
    COUNT(r.id) AS total_reports,
    COUNT(r.id) FILTER (WHERE r.status IN ('resolved', 'verified', 'closed')) AS resolved_count
FROM reports r
JOIN locations l ON l.id = r.location_id
JOIN buildings b ON b.id = r.building_id
JOIN issue_categories c ON c.id = r.category_id
WHERE r.status NOT IN ('rejected', 'cancelled')
GROUP BY b.name, l.room_code, l.label, c.name_en
HAVING COUNT(r.id) >= 2
ORDER BY total_reports DESC, b.name ASC;

-- 3. CTE + Window Function (RANK): Category breakdown ranked per building
WITH building_category_counts AS (
    SELECT
        b.name AS building_name,
        c.name_en AS category_name,
        COUNT(r.id) AS issue_count
    FROM reports r
    JOIN buildings b ON b.id = r.building_id
    JOIN issue_categories c ON c.id = r.category_id
    GROUP BY b.name, c.name_en
)
SELECT
    building_name,
    category_name,
    issue_count,
    RANK() OVER (PARTITION BY building_name ORDER BY issue_count DESC) AS rank_in_building,
    SUM(issue_count) OVER (PARTITION BY building_name) AS building_total
FROM building_category_counts
ORDER BY building_name, rank_in_building;

-- 4. Window Function (LAG): Time spent in each lifecycle stage per report
SELECT
    r.report_code,
    h.previous_status,
    h.new_status,
    h.changed_at,
    LAG(h.changed_at) OVER (PARTITION BY h.report_id ORDER BY h.changed_at) AS prev_changed_at,
    ROUND(
        EXTRACT(EPOCH FROM (
            h.changed_at - LAG(h.changed_at) OVER (PARTITION BY h.report_id ORDER BY h.changed_at)
        )) / 3600.0,
        2
    ) AS hours_since_prev_stage
FROM report_status_history h
JOIN reports r ON r.id = h.report_id
ORDER BY r.report_code, h.changed_at;

-- 5. Correlated Subquery: Reports taking longer to resolve than their category average
SELECT
    r.report_code,
    c.name_en AS category,
    ROUND(EXTRACT(EPOCH FROM (r.resolved_at - r.created_at)) / 3600.0, 1) AS resolution_hours,
    ROUND(
        (
            SELECT AVG(EXTRACT(EPOCH FROM (r2.resolved_at - r2.created_at)) / 3600.0)
            FROM reports r2
            WHERE r2.category_id = r.category_id
              AND r2.resolved_at IS NOT NULL
        )::NUMERIC,
        1
    ) AS category_avg_hours
FROM reports r
JOIN issue_categories c ON c.id = r.category_id
WHERE r.resolved_at IS NOT NULL
  AND EXTRACT(EPOCH FROM (r.resolved_at - r.created_at)) > (
      SELECT AVG(EXTRACT(EPOCH FROM (r3.resolved_at - r3.created_at)))
      FROM reports r3
      WHERE r3.category_id = r.category_id
        AND r3.resolved_at IS NOT NULL
  )
ORDER BY resolution_hours DESC;

-- 6. Staff Workload & Performance Leaderboard (CTE + LEFT JOIN + DENSE_RANK)
WITH staff_stats AS (
    SELECT
        u.id AS staff_id,
        u.full_name,
        d.name AS department_name,
        COUNT(ra.id) FILTER (WHERE ra.is_active = TRUE) AS total_assigned,
        COUNT(ra.id) FILTER (WHERE ra.is_active = TRUE AND r.status IN ('resolved', 'verified', 'closed')) AS resolved_count,
        COUNT(ra.id) FILTER (WHERE ra.is_active = TRUE AND r.status IN ('assigned', 'in_progress')) AS active_count,
        AVG(EXTRACT(EPOCH FROM (r.resolved_at - r.created_at)) / 3600.0)
            FILTER (WHERE r.resolved_at IS NOT NULL) AS avg_resolution_hours
    FROM users u
    JOIN roles ro ON ro.id = u.role_id AND ro.code = 'staff'
    LEFT JOIN departments d ON d.id = u.department_id
    LEFT JOIN report_assignments ra ON ra.assigned_to_user_id = u.id
    LEFT JOIN reports r ON r.id = ra.report_id
    GROUP BY u.id, u.full_name, d.name
)
SELECT
    full_name,
    COALESCE(department_name, 'General') AS department_name,
    total_assigned,
    active_count,
    resolved_count,
    ROUND(COALESCE(avg_resolution_hours, 0)::NUMERIC, 1) AS avg_resolution_hours,
    DENSE_RANK() OVER (ORDER BY resolved_count DESC, avg_resolution_hours ASC NULLS LAST) AS performance_rank
FROM staff_stats
ORDER BY performance_rank, full_name;

-- 7. Running monthly report volume (Cumulative SUM Window Function)
WITH monthly AS (
    SELECT
        date_trunc('month', created_at)::DATE AS month_start,
        COUNT(*) AS submitted_count,
        COUNT(*) FILTER (WHERE status IN ('resolved', 'verified', 'closed')) AS resolved_count
    FROM reports
    GROUP BY date_trunc('month', created_at)
)
SELECT
    month_start,
    submitted_count,
    resolved_count,
    SUM(submitted_count) OVER (ORDER BY month_start) AS cumulative_submitted,
    SUM(resolved_count) OVER (ORDER BY month_start) AS cumulative_resolved
FROM monthly
ORDER BY month_start;

-- 8. Index inspection example (run interactively in psql or pgAdmin)
-- EXPLAIN ANALYZE
-- SELECT report_code, title, status, due_at
-- FROM reports
-- WHERE status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
--   AND due_at < CURRENT_TIMESTAMP
-- ORDER BY due_at ASC;
