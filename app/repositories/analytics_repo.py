"""SQL Analytics repository showcasing CTEs, Window Functions, HAVING, and Subqueries."""

from typing import Any
from app.db import query_all, query_one


def get_admin_overview() -> dict[str, Any]:
    row = query_one(
        """
        SELECT
            COUNT(*) FILTER (WHERE status <> 'cancelled') AS total_reports,
            COUNT(*) FILTER (WHERE status IN ('submitted', 'under_review', 'reopened')) AS awaiting_triage,
            COUNT(*) FILTER (WHERE status IN ('assigned', 'in_progress')) AS active_work,
            COUNT(*) FILTER (WHERE status IN ('resolved', 'verified', 'closed')) AS resolved_total,
            COUNT(*) FILTER (
                WHERE due_at < CURRENT_TIMESTAMP
                  AND status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')
            ) AS overdue_count,
            COUNT(*) FILTER (WHERE is_escalated = TRUE) AS escalated_count,
            (SELECT COUNT(*) FROM duplicate_links WHERE review_status = 'pending') AS pending_duplicates,
            ROUND(
                AVG(EXTRACT(EPOCH FROM (resolved_at - created_at)) / 3600.0)
                    FILTER (WHERE resolved_at IS NOT NULL)::NUMERIC,
                1
            ) AS avg_resolution_hours
        FROM reports
        """
    )
    return row or {}


def get_by_category() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT
            c.name_en AS label,
            COUNT(r.id) AS total_count,
            COUNT(r.id) FILTER (WHERE r.status IN ('resolved', 'verified', 'closed')) AS resolved_count,
            COUNT(r.id) FILTER (WHERE r.status NOT IN ('resolved', 'verified', 'closed', 'rejected', 'cancelled')) AS open_count
        FROM issue_categories c
        LEFT JOIN reports r ON r.category_id = c.id AND r.status <> 'cancelled'
        GROUP BY c.id, c.name_en
        ORDER BY total_count DESC, c.name_en ASC
        """
    )


def get_by_building_ranked() -> list[dict[str, Any]]:
    return query_all(
        """
        WITH b_counts AS (
            SELECT
                b.name AS building_name,
                c.name_en AS category_name,
                COUNT(r.id) AS issue_count
            FROM reports r
            JOIN buildings b ON b.id = r.building_id
            JOIN issue_categories c ON c.id = r.category_id
            WHERE r.status <> 'cancelled'
            GROUP BY b.name, c.name_en
        )
        SELECT
            building_name,
            category_name,
            issue_count,
            RANK() OVER (PARTITION BY building_name ORDER BY issue_count DESC) AS rank_in_building,
            SUM(issue_count) OVER (PARTITION BY building_name) AS building_total
        FROM b_counts
        ORDER BY building_total DESC, building_name, rank_in_building
        """
    )


def get_by_status() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT status, COUNT(*) AS cnt
        FROM reports
        GROUP BY status
        ORDER BY cnt DESC, status ASC
        """
    )


def get_staff_leaderboard() -> list[dict[str, Any]]:
    return query_all(
        """
        WITH staff_stats AS (
            SELECT
                u.id,
                u.full_name,
                COALESCE(d.name, 'General') AS department_name,
                COUNT(ra.id) FILTER (WHERE ra.is_active = TRUE) AS assigned_count,
                COUNT(ra.id) FILTER (WHERE ra.is_active = TRUE AND r.status IN ('assigned', 'in_progress')) AS active_count,
                COUNT(ra.id) FILTER (WHERE ra.is_active = TRUE AND r.status IN ('resolved', 'verified', 'closed')) AS resolved_count,
                AVG(EXTRACT(EPOCH FROM (r.resolved_at - r.created_at)) / 3600.0)
                    FILTER (WHERE r.resolved_at IS NOT NULL) AS avg_hours
            FROM users u
            JOIN roles ro ON ro.id = u.role_id AND ro.code = 'staff'
            LEFT JOIN departments d ON d.id = u.department_id
            LEFT JOIN report_assignments ra ON ra.assigned_to_user_id = u.id
            LEFT JOIN reports r ON r.id = ra.report_id
            GROUP BY u.id, u.full_name, d.name
        )
        SELECT
            full_name,
            department_name,
            assigned_count,
            active_count,
            resolved_count,
            ROUND(COALESCE(avg_hours, 0)::NUMERIC, 1) AS avg_hours,
            DENSE_RANK() OVER (ORDER BY resolved_count DESC, avg_hours ASC NULLS LAST) AS perf_rank
        FROM staff_stats
        ORDER BY perf_rank, full_name
        """
    )


def get_monthly_trend() -> list[dict[str, Any]]:
    return query_all(
        """
        WITH monthly AS (
            SELECT
                date_trunc('month', created_at)::DATE AS month_start,
                COUNT(*) AS submitted_count,
                COUNT(*) FILTER (WHERE status IN ('resolved', 'verified', 'closed')) AS resolved_count
            FROM reports
            WHERE status <> 'cancelled'
            GROUP BY date_trunc('month', created_at)
        )
        SELECT
            to_char(month_start, 'Mon YYYY') AS month_label,
            submitted_count,
            resolved_count,
            SUM(submitted_count) OVER (ORDER BY month_start) AS cumulative_submitted,
            SUM(resolved_count) OVER (ORDER BY month_start) AS cumulative_resolved
        FROM monthly
        ORDER BY month_start
        """
    )


def get_slow_resolutions() -> list[dict[str, Any]]:
    """Correlated subquery: resolved reports slower than their category average."""
    return query_all(
        """
        SELECT
            r.report_code,
            r.title,
            c.name_en AS category_name,
            ROUND((EXTRACT(EPOCH FROM (r.resolved_at - r.created_at)) / 3600.0)::NUMERIC, 1) AS resolution_hours,
            ROUND((
                SELECT AVG(EXTRACT(EPOCH FROM (r2.resolved_at - r2.created_at)) / 3600.0)
                FROM reports r2
                WHERE r2.category_id = r.category_id AND r2.resolved_at IS NOT NULL
            )::NUMERIC, 1) AS category_avg_hours
        FROM reports r
        JOIN issue_categories c ON c.id = r.category_id
        WHERE r.resolved_at IS NOT NULL
          AND EXTRACT(EPOCH FROM (r.resolved_at - r.created_at)) > (
              SELECT AVG(EXTRACT(EPOCH FROM (r3.resolved_at - r3.created_at)))
              FROM reports r3
              WHERE r3.category_id = r.category_id AND r3.resolved_at IS NOT NULL
          )
        ORDER BY resolution_hours DESC
        LIMIT 10
        """
    )
