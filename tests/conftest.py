"""Pytest fixtures for CampusFix."""

import os
from pathlib import Path
import sys
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app
from app.db import execute, query_one


@pytest.fixture()
def app():
    os.environ.setdefault("FLASK_ENV", "testing")
    application = create_app("testing")
    yield application
    pool = application.extensions.get("db_pool")
    if pool is not None and not pool.closed:
        pool.close(timeout=2.0)


@pytest.fixture()
def client(app):
    return app.test_client()


def login_as(client, email: str, password: str = "DemoPass123!"):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


@pytest.fixture()
def sample_refs(app):
    with app.app_context():
        cat = query_one("SELECT id FROM issue_categories WHERE code = 'electrical'")
        loc = query_one(
            """
            SELECT l.id, l.building_id, l.department_id
            FROM locations l
            JOIN buildings b ON b.id = l.building_id
            WHERE b.code = 'AB-1' AND l.room_code = '101'
            """
        )
        student = query_one("SELECT id, email FROM users WHERE email = 'student.cse@campusfix.demo'")
        admin = query_one("SELECT id, email FROM users WHERE email = 'admin@campusfix.demo'")
        staff = query_one("SELECT id, email FROM users WHERE email = 'staff.electric@campusfix.demo'")
        return {"cat": cat, "loc": loc, "student": student, "admin": admin, "staff": staff}


@pytest.fixture()
def cleanup_report_codes(app):
    codes: list[str] = []
    yield codes
    with app.app_context():
        for code in codes:
            execute("DELETE FROM reports WHERE report_code = %s", (code,))
