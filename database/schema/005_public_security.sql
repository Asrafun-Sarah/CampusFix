-- CampusFix PostgreSQL Schema: 005_public_security.sql
-- Privacy-by-design public views exposing ONLY non-personal, public-safe fields.
-- Reporter names, emails, phones, university IDs, staff identities, and internal notes
-- are strictly excluded at the SQL view layer.

-- 1. Public-safe reports view (zero PII)
CREATE OR REPLACE VIEW v_public_reports AS
SELECT
    r.id,
    r.report_code,
    r.title,
    r.description,
    r.severity,
    r.priority_level,
    r.status,
    r.is_demo_data,
    r.due_at,
    r.is_escalated,
    r.resolved_at,
    r.closed_at,
    r.created_at,
    r.updated_at,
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
    ad.name AS assigned_department_name
FROM reports r
JOIN issue_categories c ON c.id = r.category_id
JOIN buildings b ON b.id = r.building_id
LEFT JOIN departments d ON d.id = r.department_id
JOIN locations l ON l.id = r.location_id
LEFT JOIN report_assignments ra ON ra.report_id = r.id AND ra.is_active = TRUE
LEFT JOIN departments ad ON ad.id = ra.assigned_department_id
WHERE r.is_public = TRUE;

-- 2. Public-safe status history view (masks individual names to generic role labels)
CREATE OR REPLACE VIEW v_public_report_history AS
SELECT
    h.id,
    h.report_id,
    h.previous_status,
    h.new_status,
    h.changed_at,
    CASE
        WHEN ro.code = 'admin' THEN 'Administrator'
        WHEN ro.code = 'staff' THEN 'Maintenance Team'
        WHEN ro.code IN ('student', 'teacher') THEN 'Reporter'
        ELSE 'System'
    END AS updated_by_role,
    CASE
        WHEN h.new_status = 'submitted' THEN 'Report received.'
        WHEN h.new_status = 'under_review' THEN 'Report is under administrative review.'
        WHEN h.new_status = 'assigned' THEN 'Assigned to a maintenance unit.'
        WHEN h.new_status = 'in_progress' THEN 'Repair work is underway.'
        WHEN h.new_status = 'resolved' THEN 'Maintenance reported the issue as resolved.'
        WHEN h.new_status = 'verified' THEN 'Resolution confirmed.'
        WHEN h.new_status = 'closed' THEN 'Report closed.'
        WHEN h.new_status = 'reopened' THEN 'Report reopened for follow-up.'
        WHEN h.new_status = 'rejected' THEN 'Report was closed without action.'
        WHEN h.new_status = 'cancelled' THEN 'Report cancelled by reporter.'
        ELSE 'Status updated.'
    END AS public_remarks
FROM report_status_history h
JOIN reports r ON r.id = h.report_id
LEFT JOIN users u ON u.id = h.changed_by
LEFT JOIN roles ro ON ro.id = u.role_id
WHERE r.is_public = TRUE;
