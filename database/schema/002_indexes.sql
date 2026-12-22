-- CampusFix PostgreSQL Schema: 002_indexes.sql
-- Performance indexes tuned for filtering, tracking, overdue scans, and duplicate detection.

-- Foreign-key and common lookup indexes on reports
CREATE INDEX IF NOT EXISTS idx_reports_status_created
    ON reports (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_category_status
    ON reports (category_id, status);

CREATE INDEX IF NOT EXISTS idx_reports_building_created
    ON reports (building_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_department_created
    ON reports (department_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_location_category_created
    ON reports (location_id, category_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_reporter_created
    ON reports (reporter_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_priority_desc
    ON reports (priority_score DESC, created_at DESC);

-- Partial index for fast overdue / escalation scans on active tickets only
CREATE INDEX IF NOT EXISTS idx_reports_active_due_at
    ON reports (due_at)
    WHERE status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled');

-- Full-text search index for title + description search
CREATE INDEX IF NOT EXISTS idx_reports_fts
    ON reports USING GIN (to_tsvector('english', coalesce(title, '') || ' ' || coalesce(description, '')));

-- Conditional trigram index for fuzzy duplicate detection if pg_trgm is available
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN
        EXECUTE 'CREATE INDEX IF NOT EXISTS idx_reports_title_trgm ON reports USING GIN (title gin_trgm_ops)';
    END IF;
END $$;

-- Supporting tables
CREATE INDEX IF NOT EXISTS idx_users_role_id ON users (role_id);
CREATE INDEX IF NOT EXISTS idx_users_department_id ON users (department_id);
CREATE INDEX IF NOT EXISTS idx_locations_building_id ON locations (building_id);
CREATE INDEX IF NOT EXISTS idx_status_history_report_time
    ON report_status_history (report_id, changed_at DESC);

-- Guarantee at most ONE active assignment per report
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_assignment_per_report
    ON report_assignments (report_id)
    WHERE is_active = TRUE;

CREATE INDEX IF NOT EXISTS idx_assignments_staff_active
    ON report_assignments (assigned_to_user_id, is_active);

CREATE INDEX IF NOT EXISTS idx_tasks_staff_status
    ON maintenance_tasks (assigned_staff_id, task_status);

CREATE INDEX IF NOT EXISTS idx_comments_report_created
    ON comments (report_id, created_at ASC);

CREATE INDEX IF NOT EXISTS idx_attachments_report_id
    ON attachments (report_id);

CREATE INDEX IF NOT EXISTS idx_verifications_report_id
    ON resolution_verifications (report_id, verified_at DESC);

CREATE INDEX IF NOT EXISTS idx_notifications_user_unread
    ON notifications (user_id, is_read, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_duplicate_links_status
    ON duplicate_links (review_status, similarity_score DESC);
