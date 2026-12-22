-- CampusFix PostgreSQL Schema: 004_views.sql
-- Reusable SQL views for dashboards, filtering, overdue tracking, and recurring detection.

-- 1. Rich joined summary view used across public lists, dashboards, and admin triage
CREATE OR REPLACE VIEW v_report_summary AS
SELECT
    r.id,
    r.report_code,
    r.title,
    r.description,
    r.severity,
    r.priority_score,
    r.priority_level,
    r.status,
    r.is_public,
    r.is_demo_data,
    r.due_at,
    r.is_escalated,
    r.escalated_at,
    r.resolved_at,
    r.closed_at,
    r.created_at,
    r.updated_at,
    (
        r.due_at IS NOT NULL
        AND r.due_at < CURRENT_TIMESTAMP
        AND r.status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
    ) AS is_overdue,
    c.id AS category_id,
    c.code AS category_code,
    c.name_en AS category_name_en,
    c.name_bn AS category_name_bn,
    b.id AS building_id,
    b.code AS building_code,
    b.name AS building_name,
    d.id AS department_id,
    d.code AS department_code,
    d.name AS department_name,
    l.id AS location_id,
    l.room_code,
    l.label AS location_label,
    l.location_type,
    rep.id AS reporter_id,
    rep.full_name AS reporter_name,
    rep.email AS reporter_email,
    rep_role.code AS reporter_role,
    ra.id AS active_assignment_id,
    ra.assigned_to_user_id AS assigned_staff_id,
    staff.full_name AS assigned_staff_name,
    ra.assigned_department_id,
    ad.name AS assigned_department_name,
    (SELECT COUNT(*) FROM attachments a WHERE a.report_id = r.id) AS attachment_count,
    (SELECT COUNT(*) FROM comments cm WHERE cm.report_id = r.id AND cm.is_internal = FALSE) AS public_comment_count
FROM reports r
JOIN issue_categories c ON c.id = r.category_id
JOIN buildings b ON b.id = r.building_id
LEFT JOIN departments d ON d.id = r.department_id
JOIN locations l ON l.id = r.location_id
JOIN users rep ON rep.id = r.reporter_id
JOIN roles rep_role ON rep_role.id = rep.role_id
LEFT JOIN report_assignments ra ON ra.report_id = r.id AND ra.is_active = TRUE
LEFT JOIN users staff ON staff.id = ra.assigned_to_user_id
LEFT JOIN departments ad ON ad.id = ra.assigned_department_id;

-- 2. Homepage public KPI aggregate view (single source of truth)
CREATE OR REPLACE VIEW v_public_dashboard_stats AS
SELECT
    COUNT(*) FILTER (WHERE status NOT IN ('cancelled')) AS total_reported,
    COUNT(*) FILTER (WHERE status IN ('submitted', 'under_review', 'reopened')) AS pending_issues,
    COUNT(*) FILTER (WHERE status IN ('assigned', 'in_progress')) AS in_progress_issues,
    COUNT(*) FILTER (WHERE status IN ('resolved', 'verified', 'closed')) AS resolved_issues,
    COUNT(*) FILTER (
        WHERE due_at < CURRENT_TIMESTAMP
          AND status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
    ) AS overdue_issues,
    BOOL_OR(is_demo_data) AS contains_demo_data
FROM reports;

-- 3. Overdue active reports view for admin monitoring & escalations
CREATE OR REPLACE VIEW v_overdue_reports AS
SELECT
    v.*,
    ROUND(EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - v.due_at)) / 3600.0, 1) AS overdue_hours
FROM v_report_summary v
WHERE v.is_overdue = TRUE
ORDER BY overdue_hours DESC, v.priority_score DESC;

-- 4. Recurring maintenance issue detector (same location + category >= 2 times in 180 days)
CREATE OR REPLACE VIEW v_recurring_issues AS
SELECT
    l.id AS location_id,
    b.name AS building_name,
    l.room_code,
    l.label AS location_label,
    c.id AS category_id,
    c.name_en AS category_name_en,
    COUNT(r.id) AS occurrence_count,
    COUNT(r.id) FILTER (WHERE r.status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')) AS open_count,
    MIN(r.created_at) AS first_reported_at,
    MAX(r.created_at) AS last_reported_at
FROM reports r
JOIN locations l ON l.id = r.location_id
JOIN buildings b ON b.id = r.building_id
JOIN issue_categories c ON c.id = r.category_id
WHERE r.status NOT IN ('rejected', 'cancelled')
  AND r.created_at >= CURRENT_TIMESTAMP - INTERVAL '180 days'
GROUP BY l.id, b.name, l.room_code, l.label, c.id, c.name_en
HAVING COUNT(r.id) >= 2
ORDER BY occurrence_count DESC, last_reported_at DESC;
