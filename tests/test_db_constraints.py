"""Database constraint, trigger, stored function, and view tests."""

import pytest
from psycopg import errors as pg_errors

from app.db import execute_returning, query_all, query_one, transaction


def test_public_dashboard_view_works(app):
    with app.app_context():
        row = query_one("SELECT * FROM v_public_dashboard_stats")
        assert row is not None
        assert row["total_reported"] >= 1


def test_report_triggers_and_invalid_transition(app, sample_refs, cleanup_report_codes):
    with app.app_context():
        # Create report; BEFORE INSERT trigger should populate report_code, due_at, priority_score
        created = execute_returning(
            """
            INSERT INTO reports (
                title, description, category_id, building_id, department_id,
                location_id, reporter_id, severity, is_public, is_demo_data
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'high', FALSE, TRUE)
            RETURNING id, report_code, status, priority_score, priority_level, due_at
            """,
            (
                "Pytest switch malfunction in 101",
                "Automated test verifying triggers and lifecycle state machine.",
                sample_refs["cat"]["id"],
                sample_refs["loc"]["building_id"],
                sample_refs["loc"]["department_id"],
                sample_refs["loc"]["id"],
                sample_refs["student"]["id"],
            ),
        )
        cleanup_report_codes.append(created["report_code"])

        assert created["report_code"].startswith("CF-")
        assert created["status"] == "submitted"
        assert created["due_at"] is not None
        assert created["priority_score"] >= 70

        # AFTER INSERT trigger must have logged the initial status history row
        history = query_all("SELECT * FROM report_status_history WHERE report_id = %s", (created["id"],))
        assert len(history) == 1
        assert history[0]["previous_status"] is None
        assert history[0]["new_status"] == "submitted"

        # Invalid jump submitted -> closed must be rejected by stored function
        with pytest.raises(pg_errors.RaiseException):
            with transaction() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT * FROM fn_transition_report_status(%s, 'closed', %s, 'Illegal jump')",
                        (created["id"], sample_refs["admin"]["id"]),
                    )


def test_duplicate_check_constraint_rejects_self_link(app, sample_refs, cleanup_report_codes):
    with app.app_context():
        r = execute_returning(
            """
            INSERT INTO reports (
                title, description, category_id, building_id, department_id,
                location_id, reporter_id, severity, is_public, is_demo_data
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'low', FALSE, TRUE)
            RETURNING id, report_code
            """,
            (
                "Pytest self dup test",
                "Ensuring duplicate_links check constraint rejects self-reference.",
                sample_refs["cat"]["id"],
                sample_refs["loc"]["building_id"],
                sample_refs["loc"]["department_id"],
                sample_refs["loc"]["id"],
                sample_refs["student"]["id"],
            ),
        )
        cleanup_report_codes.append(r["report_code"])

        with pytest.raises(pg_errors.CheckViolation):
            with transaction() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO duplicate_links (report_id, matched_report_id, similarity_score) VALUES (%s, %s, 99)",
                        (r["id"], r["id"]),
                    )
