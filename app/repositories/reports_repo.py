"""Reports repository: creation, rich filtering, search, duplicates, recurring detection."""

from typing import Any
from app.db import execute_returning, query_all, query_one, transaction


def get_public_stats() -> dict[str, Any]:
    row = query_one("SELECT * FROM v_public_dashboard_stats")
    return row or {
        "total_reported": 0,
        "pending_issues": 0,
        "in_progress_issues": 0,
        "resolved_issues": 0,
        "overdue_issues": 0,
        "contains_demo_data": False,
    }


def list_reports(
    *,
    public_only: bool = False,
    reporter_id: int | None = None,
    assigned_staff_id: int | None = None,
    status: str | None = None,
    category_id: int | None = None,
    building_id: int | None = None,
    department_id: int | None = None,
    priority_level: str | None = None,
    date_from: Any = None,
    date_to: Any = None,
    search: str | None = None,
    overdue_only: bool = False,
    is_overdue: bool | None = None,
    filters: dict[str, Any] | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    merged = dict(filters or {})

    direct_filters = {
        "status": status,
        "category_id": category_id,
        "building_id": building_id,
        "department_id": department_id,
        "priority_level": priority_level,
        "date_from": date_from,
        "date_to": date_to,
        "search": search,
    }

    for key, value in direct_filters.items():
        if value is not None:
            merged[key] = value

    merged["is_overdue"] = (
        overdue_only
        or bool(is_overdue)
        or bool(merged.get("is_overdue"))
        or bool(merged.get("overdue_only"))
    )

    if public_only and (reporter_id is not None or assigned_staff_id is not None):
        raise ValueError("Private user filters cannot be used with public reports.")

    view = "v_public_reports" if public_only else "v_report_summary"
    clauses: list[str] = []
    params: list[Any] = []

    if not public_only:
        if reporter_id is not None:
            clauses.append("reporter_id = %s")
            params.append(reporter_id)
        if assigned_staff_id is not None:
            clauses.append("assigned_staff_id = %s")
            params.append(assigned_staff_id)

    for key, column in (
        ("status", "status"),
        ("category_id", "category_id"),
        ("building_id", "building_id"),
        ("department_id", "department_id"),
        ("priority_level", "priority_level"),
    ):
        value = merged.get(key)
        if value not in (None, ""):
            clauses.append(f"{column} = %s")
            params.append(value)

    if merged.get("date_from"):
        clauses.append("created_at >= %s")
        params.append(merged["date_from"])

    if merged.get("date_to"):
        clauses.append("created_at < (%s::date + INTERVAL '1 day')")
        params.append(merged["date_to"])

    if merged["is_overdue"]:
        clauses.append(
            "due_at < CURRENT_TIMESTAMP AND status NOT IN "
            "('resolved', 'verified', 'closed', 'rejected', 'cancelled')"
        )

    search_term = (merged.get("search") or "").strip()
    if search_term:
        clauses.append(
            "(report_code ILIKE %s OR title ILIKE %s "
            "OR location_label ILIKE %s OR room_code ILIKE %s "
            "OR building_name ILIKE %s)"
        )
        pattern = f"%{search_term}%"
        params.extend([pattern] * 5)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    if public_only:
        ordering = """
            ORDER BY is_escalated DESC,
                CASE priority_level
                    WHEN 'urgent' THEN 4
                    WHEN 'high' THEN 3
                    WHEN 'medium' THEN 2
                    WHEN 'low' THEN 1
                    ELSE 0
                END DESC,
                created_at DESC
        """
    else:
        ordering = """
            ORDER BY is_escalated DESC, priority_score DESC, created_at DESC
        """

    return query_all(
        f"""
        SELECT *
        FROM {view}
        {where}
        {ordering}
        LIMIT %s OFFSET %s
        """,
        (*params, limit, offset),
    )


def get_report_by_code(report_code: str) -> dict[str, Any] | None:
    return query_one(
        "SELECT * FROM v_report_summary WHERE upper(report_code) = upper(%s)",
        (report_code.strip(),),
    )


def get_public_report_by_code(report_code: str) -> dict[str, Any] | None:
    return query_one(
        "SELECT * FROM v_public_reports WHERE upper(report_code) = upper(%s)",
        (report_code.strip(),),
    )


def get_public_report_history(report_id: int) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT id, report_id, previous_status, new_status,
               changed_at, updated_by_role, public_remarks
        FROM v_public_report_history
        WHERE report_id = %s
        ORDER BY changed_at ASC, id ASC
        """,
        (report_id,),
    )


def get_report_by_id(report_id: int) -> dict[str, Any] | None:
    return query_one(
        "SELECT * FROM v_report_summary WHERE id = %s",
        (report_id,),
    )


def create_report_with_attachment(
    *,
    title: str,
    description: str,
    category_id: int,
    building_id: int,
    department_id: int | None,
    location_id: int,
    reporter_id: int,
    severity: str,
    is_public: bool,
    attachment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Atomically insert report, optional attachment, and flag potential duplicates."""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO reports (
                    title, description, category_id, building_id, department_id,
                    location_id, reporter_id, severity, is_public
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, report_code, title, status, priority_level, due_at
                """,
                (
                    title.strip(),
                    description.strip(),
                    category_id,
                    building_id,
                    department_id,
                    location_id,
                    reporter_id,
                    severity,
                    is_public,
                ),
            )
            created = cur.fetchone()
            assert created is not None
            report_id = created["id"]

            if attachment:
                cur.execute(
                    """
                    INSERT INTO attachments (
                        report_id, uploaded_by, attachment_type,
                        original_filename, stored_filename, mime_type, file_size_bytes
                    )
                    VALUES (%s, %s, 'report_photo', %s, %s, %s, %s)
                    """,
                    (
                        report_id,
                        reporter_id,
                        attachment["original_filename"],
                        attachment["stored_filename"],
                        attachment["mime_type"],
                        attachment["file_size_bytes"],
                    ),
                )

            # Detect candidate duplicates for admin review (never discards report)
            cur.execute(
                "SELECT * FROM fn_find_potential_duplicates(%s, %s, %s, %s)",
                (location_id, category_id, title.strip(), report_id),
            )
            matches = cur.fetchall()
            high_matches = [m for m in matches if float(m["similarity_score"]) >= 55.0]
            for m in high_matches:
                cur.execute(
                    """
                    INSERT INTO duplicate_links (report_id, matched_report_id, similarity_score, review_status, notes)
                    VALUES (%s, %s, %s, 'pending', 'Automatically flagged on submission for administrator review.')
                    ON CONFLICT (report_id, matched_report_id) DO NOTHING
                    """,
                    (report_id, m["matched_report_id"], m["similarity_score"]),
                )

            if high_matches:
                cur.execute(
                    """
                    INSERT INTO notifications (user_id, report_id, notification_type, title, message)
                    SELECT u.id, %s, 'duplicate_flag',
                           'Potential duplicate flagged: ' || %s,
                           'Matched ' || %s || ' similar recent report(s) for review.'
                    FROM users u
                    JOIN roles ro ON ro.id = u.role_id
                    WHERE ro.code = 'admin' AND u.is_active = TRUE
                    """,
                    (report_id, created["report_code"], len(high_matches)),
                )

            created["duplicate_candidates_count"] = len(high_matches)
            return created


def find_potential_duplicates(
    location_id: int,
    category_id: int,
    title: str,
    exclude_report_id: int | None = None,
) -> list[dict[str, Any]]:
    return query_all(
        "SELECT * FROM fn_find_potential_duplicates(%s, %s, %s, %s)",
        (location_id, category_id, title.strip(), exclude_report_id),
    )


def get_report_history(report_id: int) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT h.id, h.previous_status, h.new_status, h.remarks, h.changed_at,
               COALESCE(u.full_name, 'System') AS changed_by_name,
               r.name AS changed_by_role
        FROM report_status_history h
        LEFT JOIN users u ON u.id = h.changed_by
        LEFT JOIN roles r ON r.id = u.role_id
        WHERE h.report_id = %s
        ORDER BY h.changed_at ASC, h.id ASC
        """,
        (report_id,),
    )


def get_report_attachments(report_id: int) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT a.id, a.report_id, a.attachment_type, a.original_filename,
               a.stored_filename, a.mime_type, a.file_size_bytes, a.uploaded_at,
               u.full_name AS uploaded_by_name
        FROM attachments a
        JOIN users u ON u.id = a.uploaded_by
        WHERE a.report_id = %s
        ORDER BY a.uploaded_at ASC
        """,
        (report_id,),
    )


def get_attachment_by_id(attachment_id: int) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT a.*, r.is_public, r.reporter_id
        FROM attachments a
        JOIN reports r ON r.id = a.report_id
        WHERE a.id = %s
        """,
        (attachment_id,),
    )


def get_report_comments(report_id: int, include_internal: bool = False) -> list[dict[str, Any]]:
    internal_filter = "" if include_internal else "AND c.is_internal = FALSE"
    return query_all(
        f"""
        SELECT c.id, c.body, c.is_internal, c.created_at,
               u.full_name AS author_name, ro.code AS author_role, ro.name AS author_role_name
        FROM comments c
        JOIN users u ON u.id = c.author_id
        JOIN roles ro ON ro.id = u.role_id
        WHERE c.report_id = %s {internal_filter}
        ORDER BY c.created_at ASC
        """,
        (report_id,),
    )


def get_report_verifications(report_id: int) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT v.id, v.is_confirmed, v.rating, v.feedback, v.verified_at,
               u.full_name AS verified_by_name
        FROM resolution_verifications v
        JOIN users u ON u.id = v.verified_by
        WHERE v.report_id = %s
        ORDER BY v.verified_at DESC
        """,
        (report_id,),
    )


def get_report_tasks(report_id: int) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT t.*, u.full_name AS staff_name
        FROM maintenance_tasks t
        LEFT JOIN users u ON u.id = t.assigned_staff_id
        WHERE t.report_id = %s
        ORDER BY t.created_at DESC
        """,
        (report_id,),
    )


def list_duplicate_links(review_status: str | None = None) -> list[dict[str, Any]]:
    where = "WHERE dl.review_status = %s" if review_status else ""
    params = (review_status,) if review_status else None
    return query_all(
        f"""
        SELECT dl.*,
               r1.report_code AS source_code, r1.title AS source_title, r1.status AS source_status,
               r1.created_at AS source_created_at,
               r2.report_code AS match_code, r2.title AS match_title, r2.status AS match_status,
               r2.created_at AS match_created_at,
               b.name AS building_name, l.room_code, c.name_en AS category_name,
               rev.full_name AS reviewed_by_name
        FROM duplicate_links dl
        JOIN reports r1 ON r1.id = dl.report_id
        JOIN reports r2 ON r2.id = dl.matched_report_id
        JOIN buildings b ON b.id = r1.building_id
        JOIN locations l ON l.id = r1.location_id
        JOIN issue_categories c ON c.id = r1.category_id
        LEFT JOIN users rev ON rev.id = dl.reviewed_by
        {where}
        ORDER BY (dl.review_status = 'pending') DESC, dl.similarity_score DESC, dl.created_at DESC
        """,
        params,
    )


def list_overdue_reports() -> list[dict[str, Any]]:
    return query_all("SELECT * FROM v_overdue_reports")


def list_recurring_issues() -> list[dict[str, Any]]:
    return query_all("SELECT * FROM v_recurring_issues")


def update_priority(report_id: int, priority_level: str, priority_score: int) -> dict[str, Any] | None:
    return execute_returning(
        """
        UPDATE reports
        SET priority_level = %s,
            priority_score = %s
        WHERE id = %s
        RETURNING id, report_code, priority_level, priority_score
        """,
        (priority_level, max(0, min(100, priority_score)), report_id),
    )
