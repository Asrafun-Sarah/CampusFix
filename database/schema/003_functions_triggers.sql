-- CampusFix PostgreSQL Schema: 003_functions_triggers.sql
-- Stored functions and triggers enforcing codes, SLA deadlines, priority scoring,
-- lifecycle state transitions, audit history, and escalation notifications.

-- 1. Generate human-readable unique report code: CF-YYYY-NNNNN
CREATE OR REPLACE FUNCTION fn_generate_report_code()
RETURNS VARCHAR(24)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN 'CF-' || EXTRACT(YEAR FROM CURRENT_TIMESTAMP)::INTEGER::TEXT
        || '-' || LPAD(nextval('report_code_seq')::TEXT, 5, '0');
END;
$$;

-- 2. Compute priority score (incorporates severity, safety category, and recent recurring issues)
CREATE OR REPLACE FUNCTION fn_calculate_priority_score(
    p_severity VARCHAR,
    p_category_id INTEGER,
    p_location_id INTEGER
)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_score INTEGER := 45;
    v_cat_code VARCHAR(30);
    v_recent_count INTEGER := 0;
BEGIN
    v_score := CASE p_severity
        WHEN 'low'      THEN 20
        WHEN 'medium'   THEN 45
        WHEN 'high'     THEN 70
        WHEN 'critical' THEN 90
        ELSE 45
    END;

    SELECT code INTO v_cat_code FROM issue_categories WHERE id = p_category_id;
    IF v_cat_code IN ('electrical', 'laboratory') THEN
        v_score := v_score + 10;
    ELSIF v_cat_code IN ('plumbing', 'sanitation') THEN
        v_score := v_score + 5;
    END IF;

    -- Boost priority if the same location + category has recurring reports in the past 90 days
    SELECT COUNT(*) INTO v_recent_count
    FROM reports
    WHERE location_id = p_location_id
      AND category_id = p_category_id
      AND created_at >= CURRENT_TIMESTAMP - INTERVAL '90 days'
      AND status NOT IN ('rejected', 'cancelled');

    v_score := v_score + LEAST(v_recent_count * 5, 20);
    RETURN LEAST(v_score, 100);
END;
$$;

-- 3. Map numeric priority score to discrete priority level
CREATE OR REPLACE FUNCTION fn_priority_level_from_score(p_score INTEGER)
RETURNS VARCHAR(20)
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE
        WHEN p_score >= 85 THEN 'urgent'
        WHEN p_score >= 65 THEN 'high'
        WHEN p_score >= 40 THEN 'medium'
        ELSE 'low'
    END;
$$;

-- 4. BEFORE INSERT trigger on reports: auto-code, SLA deadline, priority score & level
CREATE OR REPLACE FUNCTION fn_reports_before_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_res_hours INTEGER;
BEGIN
    IF NEW.report_code IS NULL OR trim(NEW.report_code) = '' THEN
        NEW.report_code := fn_generate_report_code();
    END IF;

    IF NEW.due_at IS NULL THEN
        SELECT resolution_hours INTO v_res_hours
        FROM sla_policies
        WHERE category_id = NEW.category_id
          AND severity = NEW.severity
        LIMIT 1;

        IF v_res_hours IS NULL THEN
            v_res_hours := CASE NEW.severity
                WHEN 'critical' THEN 12
                WHEN 'high'     THEN 24
                WHEN 'medium'   THEN 72
                ELSE 168
            END;
        END IF;

        NEW.due_at := COALESCE(NEW.created_at, CURRENT_TIMESTAMP) + make_interval(hours => v_res_hours);
    END IF;

    NEW.priority_score := fn_calculate_priority_score(NEW.severity, NEW.category_id, NEW.location_id);
    NEW.priority_level := fn_priority_level_from_score(NEW.priority_score);
    NEW.updated_at := CURRENT_TIMESTAMP;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_reports_before_insert ON reports;
CREATE TRIGGER trg_reports_before_insert
    BEFORE INSERT ON reports
    FOR EACH ROW
    EXECUTE FUNCTION fn_reports_before_insert();

-- 5. Generic updated_at maintainer
CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_reports_updated_at ON reports;
CREATE TRIGGER trg_reports_updated_at
    BEFORE UPDATE ON reports
    FOR EACH ROW
    EXECUTE FUNCTION fn_set_updated_at();

DROP TRIGGER IF EXISTS trg_tasks_updated_at ON maintenance_tasks;
CREATE TRIGGER trg_tasks_updated_at
    BEFORE UPDATE ON maintenance_tasks
    FOR EACH ROW
    EXECUTE FUNCTION fn_set_updated_at();

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION fn_set_updated_at();

-- 6. AFTER INSERT trigger on reports: log initial status history record
CREATE OR REPLACE FUNCTION fn_reports_initial_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO report_status_history (report_id, previous_status, new_status, changed_by, remarks, changed_at)
    VALUES (NEW.id, NULL, NEW.status, NEW.reporter_id, 'Report submitted.', NEW.created_at);
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_reports_initial_history ON reports;
CREATE TRIGGER trg_reports_initial_history
    AFTER INSERT ON reports
    FOR EACH ROW
    EXECUTE FUNCTION fn_reports_initial_history();

-- 7. BEFORE INSERT trigger on report_assignments: deactivate prior active assignment
CREATE OR REPLACE FUNCTION fn_assignment_deactivate_prev()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.is_active THEN
        UPDATE report_assignments
        SET is_active = FALSE
        WHERE report_id = NEW.report_id AND is_active = TRUE;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_assignment_deactivate_prev ON report_assignments;
CREATE TRIGGER trg_assignment_deactivate_prev
    BEFORE INSERT ON report_assignments
    FOR EACH ROW
    EXECUTE FUNCTION fn_assignment_deactivate_prev();

-- 8. Workflow state-machine transition validator
CREATE OR REPLACE FUNCTION fn_is_valid_transition(p_from VARCHAR, p_to VARCHAR)
RETURNS BOOLEAN
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE
        WHEN p_from = 'submitted'    THEN p_to IN ('under_review', 'rejected', 'cancelled', 'assigned')
        WHEN p_from = 'under_review' THEN p_to IN ('assigned', 'rejected', 'cancelled')
        WHEN p_from = 'assigned'     THEN p_to IN ('in_progress', 'under_review', 'cancelled')
        WHEN p_from = 'in_progress'  THEN p_to IN ('resolved', 'assigned')
        WHEN p_from = 'resolved'     THEN p_to IN ('verified', 'reopened', 'closed')
        WHEN p_from = 'verified'     THEN p_to IN ('closed', 'reopened')
        WHEN p_from = 'closed'       THEN p_to IN ('reopened')
        WHEN p_from = 'reopened'     THEN p_to IN ('under_review', 'assigned', 'in_progress')
        ELSE FALSE
    END;
$$;

-- 9. Atomic lifecycle transition stored function (runs inside caller's transaction)
CREATE OR REPLACE FUNCTION fn_transition_report_status(
    p_report_id   BIGINT,
    p_new_status  VARCHAR,
    p_actor_id    BIGINT,
    p_remarks     TEXT DEFAULT ''
)
RETURNS TABLE (
    report_id       BIGINT,
    report_code     VARCHAR,
    previous_status VARCHAR,
    new_status      VARCHAR
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_prev_status VARCHAR(20);
    v_report_code VARCHAR(24);
    v_reporter_id BIGINT;
    v_title       VARCHAR(160);
    v_staff_id    BIGINT;
BEGIN
    SELECT r.status, r.report_code, r.reporter_id, r.title
    INTO v_prev_status, v_report_code, v_reporter_id, v_title
    FROM reports r
    WHERE r.id = p_report_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Report % does not exist.', p_report_id;
    END IF;

    IF v_prev_status = p_new_status THEN
        RAISE EXCEPTION 'Report % is already in status %.', v_report_code, p_new_status;
    END IF;

    IF NOT fn_is_valid_transition(v_prev_status, p_new_status) THEN
        RAISE EXCEPTION 'Invalid status transition from % to % for report %.',
            v_prev_status, p_new_status, v_report_code;
    END IF;

    UPDATE reports
    SET status = p_new_status,
        resolved_at = CASE WHEN p_new_status = 'resolved' THEN CURRENT_TIMESTAMP ELSE resolved_at END,
        closed_at   = CASE WHEN p_new_status = 'closed' THEN CURRENT_TIMESTAMP ELSE closed_at END,
        is_escalated = CASE
            WHEN p_new_status IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
                THEN FALSE
            ELSE is_escalated
        END
    WHERE id = p_report_id;

    INSERT INTO report_status_history (report_id, previous_status, new_status, changed_by, remarks)
    VALUES (p_report_id, v_prev_status, p_new_status, p_actor_id, COALESCE(p_remarks, ''));

    -- Notify reporter (if someone else made the update)
    IF v_reporter_id IS DISTINCT FROM p_actor_id THEN
        INSERT INTO notifications (user_id, report_id, notification_type, title, message)
        VALUES (
            v_reporter_id,
            p_report_id,
            'status_update',
            'Report ' || v_report_code || ' updated',
            'Status changed from ' || replace(v_prev_status, '_', ' ')
                || ' to ' || replace(p_new_status, '_', ' ')
                || CASE WHEN coalesce(trim(p_remarks), '') <> '' THEN ': ' || trim(p_remarks) ELSE '.' END
        );
    END IF;

    -- Notify active assigned maintenance staff (if someone else updated, e.g., reopened)
    SELECT assigned_to_user_id INTO v_staff_id
    FROM report_assignments
    WHERE report_assignments.report_id = p_report_id AND is_active = TRUE
    LIMIT 1;

    IF v_staff_id IS NOT NULL
       AND v_staff_id IS DISTINCT FROM p_actor_id
       AND v_staff_id IS DISTINCT FROM v_reporter_id THEN
        INSERT INTO notifications (user_id, report_id, notification_type, title, message)
        VALUES (
            v_staff_id,
            p_report_id,
            'status_update',
            'Assigned report ' || v_report_code || ' updated',
            '"' || v_title || '" is now ' || replace(p_new_status, '_', ' ') || '.'
        );
    END IF;

    RETURN QUERY SELECT p_report_id, v_report_code, v_prev_status, p_new_status;
END;
$$;

-- 10. Duplicate report detection helper (returns candidate similar reports; never deletes)
CREATE OR REPLACE FUNCTION fn_find_potential_duplicates(
    p_location_id       INTEGER,
    p_category_id       INTEGER,
    p_title             TEXT,
    p_exclude_report_id BIGINT DEFAULT NULL
)
RETURNS TABLE (
    matched_report_id BIGINT,
    report_code       VARCHAR,
    title             VARCHAR,
    status            VARCHAR,
    created_at        TIMESTAMPTZ,
    similarity_score  NUMERIC(5, 2)
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_has_trgm BOOLEAN;
BEGIN
    SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') INTO v_has_trgm;

    IF v_has_trgm THEN
        RETURN QUERY
        SELECT
            r.id,
            r.report_code,
            r.title,
            r.status,
            r.created_at,
            ROUND(
                LEAST(
                    100.0,
                    (CASE WHEN r.location_id = p_location_id THEN 35 ELSE 0 END) +
                    (CASE WHEN r.category_id = p_category_id THEN 25 ELSE 0 END) +
                    (similarity(lower(r.title), lower(coalesce(p_title, ''))) * 40)
                )::NUMERIC,
                2
            ) AS score
        FROM reports r
        WHERE (p_exclude_report_id IS NULL OR r.id <> p_exclude_report_id)
          AND r.status NOT IN ('rejected', 'cancelled')
          AND r.created_at >= CURRENT_TIMESTAMP - INTERVAL '60 days'
          AND (
              (r.location_id = p_location_id AND r.category_id = p_category_id)
              OR similarity(lower(r.title), lower(coalesce(p_title, ''))) >= 0.35
          )
        ORDER BY score DESC, r.created_at DESC
        LIMIT 5;
    ELSE
        RETURN QUERY
        SELECT
            r.id,
            r.report_code,
            r.title,
            r.status,
            r.created_at,
            ROUND(
                LEAST(
                    100.0,
                    (CASE WHEN r.location_id = p_location_id THEN 40 ELSE 0 END) +
                    (CASE WHEN r.category_id = p_category_id THEN 30 ELSE 0 END) +
                    (CASE WHEN lower(r.title) LIKE '%' || lower(left(coalesce(trim(p_title), ''), 16)) || '%'
                          THEN 30 ELSE 0 END)
                )::NUMERIC,
                2
            ) AS score
        FROM reports r
        WHERE (p_exclude_report_id IS NULL OR r.id <> p_exclude_report_id)
          AND r.status NOT IN ('rejected', 'cancelled')
          AND r.created_at >= CURRENT_TIMESTAMP - INTERVAL '60 days'
          AND r.location_id = p_location_id
          AND r.category_id = p_category_id
        ORDER BY score DESC, r.created_at DESC
        LIMIT 5;
    END IF;
END;
$$;

-- 11. Escalation sweep: flag overdue reports and notify active admins
CREATE OR REPLACE FUNCTION fn_flag_overdue_reports()
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_rec RECORD;
    v_admin RECORD;
    v_count INTEGER := 0;
BEGIN
    FOR v_rec IN
        SELECT r.id, r.report_code, r.title, r.due_at
        FROM reports r
        WHERE r.is_escalated = FALSE
          AND r.due_at IS NOT NULL
          AND r.due_at < CURRENT_TIMESTAMP
          AND r.status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
        FOR UPDATE
    LOOP
        UPDATE reports
        SET is_escalated = TRUE,
            escalated_at = CURRENT_TIMESTAMP,
            priority_score = LEAST(priority_score + 15, 100),
            priority_level = fn_priority_level_from_score(LEAST(priority_score + 15, 100))
        WHERE id = v_rec.id;

        FOR v_admin IN
            SELECT u.id
            FROM users u
            JOIN roles ro ON ro.id = u.role_id
            WHERE ro.code = 'admin' AND u.is_active = TRUE
        LOOP
            INSERT INTO notifications (user_id, report_id, notification_type, title, message)
            VALUES (
                v_admin.id,
                v_rec.id,
                'escalation',
                'Overdue escalation: ' || v_rec.report_code,
                '"' || v_rec.title || '" passed its expected resolution deadline.'
            );
        END LOOP;

        v_count := v_count + 1;
    END LOOP;

    RETURN v_count;
END;
$$;
