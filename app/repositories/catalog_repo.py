"""Reference catalog repository: departments, buildings, locations, categories, SLAs."""

from typing import Any
from app.db import execute_returning, query_all


def list_departments(
    active_only: bool = True, academic_only: bool = False
) -> list[dict[str, Any]]:
    clauses = []
    if active_only:
        clauses.append("is_active = TRUE")
    if academic_only:
        clauses.append("is_academic = TRUE")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return query_all(
        f"SELECT id, code, name, is_pilot, is_demo_data, is_active, is_academic "
        f"FROM departments {where} ORDER BY name"
    )


def list_buildings(active_only: bool = True) -> list[dict[str, Any]]:
    where = "WHERE is_active = TRUE" if active_only else ""
    return query_all(
        f"SELECT id, code, name, zone, floors, is_demo_data, is_active FROM buildings {where} ORDER BY name"
    )


def list_categories(active_only: bool = True) -> list[dict[str, Any]]:
    where = "WHERE c.is_active = TRUE" if active_only else ""
    return query_all(
        f"""
        SELECT c.id, c.code, c.name_en, c.name_bn, c.description,
               c.default_department_id, c.is_active,
               d.name AS default_department_name
        FROM issue_categories c
        LEFT JOIN departments d ON d.id = c.default_department_id
        {where}
        ORDER BY c.id
        """
    )


def list_locations(building_id: int | None = None, active_only: bool = True) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if active_only:
        clauses.append("l.is_active = TRUE")
    if building_id:
        clauses.append("l.building_id = %s")
        params.append(building_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return query_all(
        f"""
        SELECT l.id, l.building_id, l.department_id, l.room_code, l.label,
               l.floor_number, l.location_type, l.is_active, l.is_demo_data,
               b.name AS building_name, b.code AS building_code,
               d.name AS department_name
        FROM locations l
        JOIN buildings b ON b.id = l.building_id
        LEFT JOIN departments d ON d.id = l.department_id
        {where}
        ORDER BY b.name, l.floor_number, l.room_code
        """,
        tuple(params) if params else None,
    )


def list_sla_policies() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT s.id, s.category_id, s.severity, s.response_hours, s.resolution_hours,
               c.name_en AS category_name
        FROM sla_policies s
        JOIN issue_categories c ON c.id = s.category_id
        ORDER BY c.id,
                 CASE s.severity
                     WHEN 'critical' THEN 1
                     WHEN 'high' THEN 2
                     WHEN 'medium' THEN 3
                     ELSE 4
                 END
        """
    )


def create_department(code: str, name: str, is_pilot: bool = False) -> dict[str, Any] | None:
    return execute_returning(
        """
        INSERT INTO departments (code, name, is_pilot, is_demo_data)
        VALUES (upper(%s), %s, %s, FALSE)
        RETURNING *
        """,
        (code.strip(), name.strip(), is_pilot),
    )


def create_building(code: str, name: str, zone: str, floors: int) -> dict[str, Any] | None:
    return execute_returning(
        """
        INSERT INTO buildings (code, name, zone, floors, is_demo_data)
        VALUES (upper(%s), %s, %s, %s, FALSE)
        RETURNING *
        """,
        (code.strip(), name.strip(), zone.strip() or "Academic Zone", floors),
    )


def create_location(
    building_id: int,
    department_id: int | None,
    room_code: str,
    label: str,
    floor_number: int,
    location_type: str,
) -> dict[str, Any] | None:
    return execute_returning(
        """
        INSERT INTO locations (building_id, department_id, room_code, label, floor_number, location_type, is_demo_data)
        VALUES (%s, %s, upper(%s), %s, %s, %s, FALSE)
        RETURNING *
        """,
        (building_id, department_id, room_code.strip(), label.strip(), floor_number, location_type),
    )


def create_category(
    code: str,
    name_en: str,
    name_bn: str,
    description: str,
    default_department_id: int | None,
) -> dict[str, Any] | None:
    return execute_returning(
        """
        INSERT INTO issue_categories (code, name_en, name_bn, description, default_department_id)
        VALUES (lower(%s), %s, %s, %s, %s)
        RETURNING *
        """,
        (code.strip().replace(" ", "_"), name_en.strip(), name_bn.strip() or name_en.strip(), description.strip(), default_department_id),
    )


def update_sla_policy(policy_id: int, response_hours: int, resolution_hours: int) -> dict[str, Any] | None:
    return execute_returning(
        """
        UPDATE sla_policies
        SET response_hours = %s,
            resolution_hours = %s
        WHERE id = %s
        RETURNING *
        """,
        (response_hours, resolution_hours, policy_id),
    )
