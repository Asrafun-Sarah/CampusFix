"""Workflow repository: transitions, assignments, tasks, comments, verifications, escalations."""

from typing import Any
from app.db import execute_returning, query_all, query_one, transaction

ALLOWED_NEXT_STATUSES: dict[str, tuple[str, ...]] = {
    "submitted": ("under_review", "assigned", "rejected", "cancelled"),
    "under_review": ("assigned", "rejected", "cancelled"),
    "assigned": ("in_progress", "under_review", "cancelled"),
    "in_progress": ("resolved", "assigned"),
    "resolved": ("verified", "reopened", "closed"),
    "verified": ("closed", "reopened"),
    "closed": ("reopened",),
    "reopened": ("under_review", "assigned", "in_progress"),
    "rejected": (),
    "cancelled": (),
}


def transition_status(report_id: int, new_status: str, actor_id: int, remarks: str = "") -> dict[str, Any]:
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM fn_transition_report_status(%s, %s, %s, %s)",
                (report_id, new_status, actor_id, remarks.strip()),
            )
            row = cur.fetchone()
            assert row is not None
            return row


def assign_report(
    *,
    report_id: int,
    assigned_to_user_id: int | None,
    assigned_department_id: int | None,
    assigned_by: int,
    due_at: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Atomically assign report, create staff task, move status to assigned if eligible, and notify."""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, report_code, title, status FROM reports WHERE id = %s FOR UPDATE", (report_id,))
            rep = cur.fetchone()
            if not rep:
                raise ValueError("Report not found.")

            cur.execute(
                """
                INSERT INTO report_assignments (
                    report_id, assigned_to_user_id, assigned_department_id,
                    assigned_by, due_at, is_active, notes
                )
                VALUES (%s, %s, %s, %s, NULLIF(%s, '')::TIMESTAMPTZ, TRUE, %s)
                RETURNING *
                """,
                (report_id, assigned_to_user_id, assigned_department_id, assigned_by, due_at or "", notes.strip()),
            )
            assignment = cur.fetchone()
            assert assignment is not None

            if assigned_to_user_id:
                cur.execute(
                    """
                    INSERT INTO maintenance_tasks (
                        report_id, assignment_id, assigned_staff_id, task_title, work_notes, task_status
                    )
                    VALUES (%s, %s, %s, %s, %s, 'pending')
                    """,
                    (
                        report_id,
                        assignment["id"],
                        assigned_to_user_id,
                        f"Resolve: {rep['title'][:120]}",
                        notes.strip(),
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO notifications (user_id, report_id, notification_type, title, message)
                    VALUES (%s, %s, 'assignment', %s, %s)
                    """,
                    (
                        assigned_to_user_id,
                        report_id,
                        f"New task assigned: {rep['report_code']}",
                        f'You were assigned "{rep["title"]}". {notes.strip()}'.strip(),
                    ),
                )

            if rep["status"] in ("submitted", "under_review", "reopened"):
                cur.execute(
                    "SELECT * FROM fn_transition_report_status(%s, 'assigned', %s, %s)",
                    (report_id, assigned_by, notes.strip() or "Assigned to maintenance team."),
                )

            if due_at:
                cur.execute("UPDATE reports SET due_at = %s::TIMESTAMPTZ WHERE id = %s", (due_at, report_id))

            return assignment


def add_comment(report_id: int, author_id: int, body: str, is_internal: bool = False) -> dict[str, Any]:
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO comments (report_id, author_id, body, is_internal)
                VALUES (%s, %s, %s, %s)
                RETURNING *
                """,
                (report_id, author_id, body.strip(), is_internal),
            )
            comment = cur.fetchone()
            assert comment is not None

            if not is_internal:
                cur.execute("SELECT reporter_id, report_code FROM reports WHERE id = %s", (report_id,))
                rep = cur.fetchone()
                if rep and rep["reporter_id"] != author_id:
                    cur.execute(
                        """
                        INSERT INTO notifications (user_id, report_id, notification_type, title, message)
                        VALUES (%s, %s, 'comment', %s, %s)
                        """,
                        (
                            rep["reporter_id"],
                            report_id,
                            f"New update on {rep['report_code']}",
                            body.strip()[:220],
                        ),
                    )
            return comment


def record_verification(
    report_id: int,
    verified_by: int,
    is_confirmed: bool,
    rating: int | None,
    feedback: str,
) -> dict[str, Any]:
    """Atomically record resolution verification and transition to verified or reopened."""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO resolution_verifications (report_id, verified_by, is_confirmed, rating, feedback)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
                """,
                (report_id, verified_by, is_confirmed, rating, feedback.strip()),
            )
            ver = cur.fetchone()
            assert ver is not None

            next_status = "verified" if is_confirmed else "reopened"
            remarks = feedback.strip() or (
                "Resolution confirmed by reporter." if is_confirmed else "Reporter reported the issue is not yet resolved."
            )
            cur.execute(
                "SELECT * FROM fn_transition_report_status(%s, %s, %s, %s)",
                (report_id, next_status, verified_by, remarks),
            )
            return ver


def update_staff_task(
    task_id: int,
    staff_user_id: int,
    is_admin: bool,
    task_status: str,
    work_notes: str,
    materials_used: str,
    sync_report_status: bool = True,
) -> dict[str, Any]:
    """Update a maintenance task and optionally synchronize parent report status."""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.*, r.status AS report_status
                FROM maintenance_tasks t
                JOIN reports r ON r.id = t.report_id
                WHERE t.id = %s
                FOR UPDATE
                """,
                (task_id,),
            )
            task = cur.fetchone()
            if not task:
                raise ValueError("Task not found.")
            if not is_admin and task["assigned_staff_id"] != staff_user_id:
                raise PermissionError("You are not assigned to this task.")

            cur.execute(
                """
                UPDATE maintenance_tasks
                SET task_status = %s,
                    work_notes = %s,
                    materials_used = %s,
                    started_at = CASE
                        WHEN %s = 'in_progress' AND started_at IS NULL THEN CURRENT_TIMESTAMP
                        ELSE started_at
                    END,
                    completed_at = CASE
                        WHEN %s = 'completed' THEN CURRENT_TIMESTAMP
                        ELSE completed_at
                    END
                WHERE id = %s
                RETURNING *
                """,
                (task_status, work_notes.strip(), materials_used.strip(), task_status, task_status, task_id),
            )
            updated = cur.fetchone()
            assert updated is not None

            if sync_report_status:
                if task_status == "in_progress" and task["report_status"] in ("assigned", "reopened"):
                    cur.execute(
                        "SELECT * FROM fn_transition_report_status(%s, 'in_progress', %s, %s)",
                        (task["report_id"], staff_user_id, work_notes.strip() or "Work started."),
                    )
                elif task_status == "completed" and task["report_status"] in ("assigned", "in_progress"):
                    if task["report_status"] == "assigned":
                        cur.execute(
                            "SELECT * FROM fn_transition_report_status(%s, 'in_progress', %s, %s)",
                            (task["report_id"], staff_user_id, "Repair started and completed."),
                        )
                    cur.execute(
                        "SELECT * FROM fn_transition_report_status(%s, 'resolved', %s, %s)",
                        (task["report_id"], staff_user_id, work_notes.strip() or "Task marked completed."),
                    )

            return updated


def add_resolution_attachment(report_id: int, uploaded_by: int, attachment: dict[str, Any]) -> dict[str, Any] | None:
    return execute_returning(
        """
        INSERT INTO attachments (
            report_id, uploaded_by, attachment_type,
            original_filename, stored_filename, mime_type, file_size_bytes
        )
        VALUES (%s, %s, 'resolution_photo', %s, %s, %s, %s)
        RETURNING *
        """,
        (
            report_id,
            uploaded_by,
            attachment["original_filename"],
            attachment["stored_filename"],
            attachment["mime_type"],
            attachment["file_size_bytes"],
        ),
    )


def list_staff_tasks(staff_user_id: int, include_all: bool = False) -> list[dict[str, Any]]:
    where = "" if include_all else "WHERE t.assigned_staff_id = %s"
    params = None if include_all else (staff_user_id,)
    return query_all(
        f"""
        SELECT t.*,
               r.report_code, r.title AS report_title, r.status AS report_status,
               r.severity, r.priority_level, r.due_at, r.is_escalated,
               b.name AS building_name, l.room_code, l.label AS location_label,
               c.name_en AS category_name,
               u.full_name AS staff_name
        FROM maintenance_tasks t
        JOIN reports r ON r.id = t.report_id
        JOIN buildings b ON b.id = r.building_id
        JOIN locations l ON l.id = r.location_id
        JOIN issue_categories c ON c.id = r.category_id
        LEFT JOIN users u ON u.id = t.assigned_staff_id
        {where}
        ORDER BY (t.task_status = 'completed') ASC, r.is_escalated DESC, r.priority_score DESC, t.created_at DESC
        """,
        params,
    )


def get_task_by_id(task_id: int) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT t.*,
               r.report_code, r.title AS report_title, r.description AS report_description,
               r.status AS report_status, r.severity, r.priority_level, r.due_at, r.is_escalated,
               b.name AS building_name, l.room_code, l.label AS location_label,
               c.name_en AS category_name, rep.full_name AS reporter_name,
               u.full_name AS staff_name
        FROM maintenance_tasks t
        JOIN reports r ON r.id = t.report_id
        JOIN buildings b ON b.id = r.building_id
        JOIN locations l ON l.id = r.location_id
        JOIN issue_categories c ON c.id = r.category_id
        JOIN users rep ON rep.id = r.reporter_id
        LEFT JOIN users u ON u.id = t.assigned_staff_id
        WHERE t.id = %s
        """,
        (task_id,),
    )


def review_duplicate_link(link_id: int, review_status: str, reviewer_id: int, notes: str = "") -> dict[str, Any] | None:
    return execute_returning(
        """
        UPDATE duplicate_links
        SET review_status = %s,
            reviewed_by = %s,
            notes = %s,
            reviewed_at = CURRENT_TIMESTAMP
        WHERE id = %s
        RETURNING *
        """,
        (review_status, reviewer_id, notes.strip(), link_id),
    )


def run_escalation_sweep() -> int:
    row = query_one("SELECT fn_flag_overdue_reports() AS flagged")
    return int(row["flagged"]) if row else 0
