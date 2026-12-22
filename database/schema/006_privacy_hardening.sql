-- Restrict public dashboard aggregates to reports explicitly marked public.
-- This migration does not modify existing report records.

CREATE OR REPLACE VIEW v_public_dashboard_stats AS
SELECT
    COUNT(*) FILTER (WHERE status NOT IN ('cancelled')) AS total_reported,
    COUNT(*) FILTER (
        WHERE status IN ('submitted', 'under_review', 'reopened')
    ) AS pending_issues,
    COUNT(*) FILTER (
        WHERE status IN ('assigned', 'in_progress')
    ) AS in_progress_issues,
    COUNT(*) FILTER (
        WHERE status IN ('resolved', 'verified', 'closed')
    ) AS resolved_issues,
    COUNT(*) FILTER (
        WHERE due_at < CURRENT_TIMESTAMP
          AND status NOT IN (
              'resolved', 'verified', 'closed', 'rejected', 'cancelled'
          )
    ) AS overdue_issues,
    COALESCE(BOOL_OR(is_demo_data), FALSE) AS contains_demo_data
FROM reports
WHERE is_public = TRUE;
