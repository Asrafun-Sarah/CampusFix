"""Notifications repository."""

from typing import Any
from app.db import execute, query_all


def list_for_user(user_id: int, limit: int = 50) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT n.id, n.report_id, n.notification_type, n.title, n.message,
               n.is_read, n.created_at, r.report_code
        FROM notifications n
        LEFT JOIN reports r ON r.id = n.report_id
        WHERE n.user_id = %s
        ORDER BY n.is_read ASC, n.created_at DESC
        LIMIT %s
        """,
        (user_id, limit),
    )


def mark_read(notification_id: int, user_id: int) -> int:
    return execute(
        "UPDATE notifications SET is_read = TRUE WHERE id = %s AND user_id = %s",
        (notification_id, user_id),
    )


def mark_all_read(user_id: int) -> int:
    return execute(
        "UPDATE notifications SET is_read = TRUE WHERE user_id = %s AND is_read = FALSE",
        (user_id,),
    )
