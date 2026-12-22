"""User and role data access queries."""

from typing import Any
from app.db import execute_returning, query_all, query_one


def find_by_email(email: str) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT u.id, u.full_name, u.email, u.university_id, u.password_hash,
               u.role_id, u.department_id, u.phone, u.preferred_lang,
               u.is_active, u.is_demo_data, u.created_at,
               u.verification_status, u.verification_note,
               r.code AS role_code, r.name AS role_name,
               d.name AS department_name
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN departments d ON d.id = u.department_id
        WHERE lower(u.email) = lower(%s)
        """,
        (email.strip(),),
    )


def find_by_id(user_id: int) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT u.id, u.full_name, u.email, u.university_id,
               u.role_id, u.department_id, u.phone, u.preferred_lang,
               u.is_active, u.is_demo_data, u.created_at,
               u.verification_status, u.verification_note,
               r.code AS role_code, r.name AS role_name,
               d.name AS department_name
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN departments d ON d.id = u.department_id
        WHERE u.id = %s
        """,
        (user_id,),
    )


def create_user(
    full_name: str,
    email: str,
    password_hash: str,
    role_code: str = "student",
    university_id: str | None = None,
    department_id: int | None = None,
    phone: str | None = None,
    preferred_lang: str = "en",
    verification_status: str = "verified",
) -> dict[str, Any]:
    if verification_status not in ("pending", "verified", "rejected"):
        raise ValueError("Invalid verification status.")

    row = execute_returning(
        """
        INSERT INTO users (
            full_name, email, university_id, password_hash, role_id,
            department_id, phone, preferred_lang, verification_status
        )
        VALUES (
            %s, lower(%s), %s, %s,
            (SELECT id FROM roles WHERE code = %s),
            %s, %s, %s, %s
        )
        RETURNING id, full_name, email, university_id, preferred_lang,
                  is_active, verification_status
        """,
        (
            full_name.strip(),
            email.strip(),
            (university_id or "").strip() or None,
            password_hash,
            role_code,
            department_id,
            (phone or "").strip() or None,
            preferred_lang if preferred_lang in ("en", "bn") else "en",
            verification_status,
        ),
    )
    assert row is not None
    return row


def update_profile(
    user_id: int,
    full_name: str,
    department_id: int | None,
    phone: str | None,
    preferred_lang: str,
) -> dict[str, Any] | None:
    return execute_returning(
        """
        UPDATE users
        SET full_name = %s,
            department_id = %s,
            phone = %s,
            preferred_lang = %s
        WHERE id = %s
        RETURNING id, full_name, email, department_id, phone, preferred_lang
        """,
        (
            full_name.strip(),
            department_id,
            (phone or "").strip() or None,
            preferred_lang if preferred_lang in ("en", "bn") else "en",
            user_id,
        ),
    )


def list_roles() -> list[dict[str, Any]]:
    return query_all("SELECT id, code, name, description FROM roles ORDER BY id")


def list_staff_users() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT u.id, u.full_name, u.email, u.department_id, d.name AS department_name
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN departments d ON d.id = u.department_id
        WHERE r.code = 'staff' AND u.is_active = TRUE
        ORDER BY u.full_name
        """
    )


def list_all_users() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT u.id, u.full_name, u.email, u.university_id, u.phone,
               u.is_active, u.is_demo_data, u.created_at,
               u.verification_status, u.verification_note, u.reviewed_at,
               r.id AS role_id, r.code AS role_code, r.name AS role_name,
               d.id AS department_id, d.name AS department_name,
               (SELECT COUNT(*) FROM reports rep WHERE rep.reporter_id = u.id) AS submitted_count
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN departments d ON d.id = u.department_id
        ORDER BY
            CASE WHEN u.verification_status = 'pending' THEN 0 ELSE 1 END,
            r.id DESC, u.full_name ASC
        """
    )


def admin_update_user(user_id: int, role_id: int, department_id: int | None, is_active: bool) -> dict[str, Any] | None:
    return execute_returning(
        """
        UPDATE users
        SET role_id = %s,
            department_id = %s,
            is_active = %s
        WHERE id = %s
        RETURNING id, full_name, email, role_id, department_id, is_active
        """,
        (role_id, department_id, is_active, user_id),
    )



def review_student_verification(
    user_id: int,
    admin_id: int,
    status: str,
    note: str | None = None,
) -> dict[str, Any] | None:
    """Approve or reject a pending student registration."""
    if status not in ("verified", "rejected"):
        raise ValueError("Invalid verification status.")

    return execute_returning(
        """
        UPDATE users
        SET verification_status = %s,
            reviewed_by = %s,
            reviewed_at = CURRENT_TIMESTAMP,
            verification_note = %s
        WHERE id = %s
          AND verification_status = 'pending'
          AND role_id = (SELECT id FROM roles WHERE code = 'student')
        RETURNING id, full_name, email, verification_status
        """,
        (status, admin_id, (note or "").strip() or None, user_id),
    )
