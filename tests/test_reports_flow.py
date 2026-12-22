"""End-to-end lifecycle test: submit -> assign -> in_progress -> resolve -> verify -> close."""

import re
from app.db import query_one
from tests.conftest import login_as


def test_homepage_and_public_api(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"CampusFix" in r.data

    stats = client.get("/api/v1/stats")
    assert stats.status_code == 200
    data = stats.get_json()
    assert data["total_reported"] >= 1


def test_full_report_lifecycle(app, client, sample_refs, cleanup_report_codes):
    # 1. Student submits report
    login_as(client, "student.cse@campusfix.demo")
    r_create = client.post(
        "/reports/new",
        data={
            "title": "Pytest projector socket loose in 101",
            "category_id": sample_refs["cat"]["id"],
            "building_id": sample_refs["loc"]["building_id"],
            "department_id": sample_refs["loc"]["department_id"],
            "location_id": sample_refs["loc"]["id"],
            "severity": "high",
            "description": "Wall socket next to podium sparks lightly when projector cord moves.",
            "is_public": "on",
        },
        follow_redirects=False,
    )
    assert r_create.status_code == 302
    match = re.search(r"/reports/(CF-\d{4}-\d{5})", r_create.headers["Location"])
    assert match, r_create.headers["Location"]
    code = match.group(1)
    cleanup_report_codes.append(code)

    # Logout student
    client.post("/auth/logout")

    # 2. Admin assigns report to electrical staff
    login_as(client, "admin@campusfix.demo")
    r_assign = client.post(
        f"/admin/reports/{code}/assign",
        data={
            "assigned_to_user_id": sample_refs["staff"]["id"],
            "notes": "Please tighten and inspect wall socket.",
        },
        follow_redirects=True,
    )
    assert r_assign.status_code == 200
    with app.app_context():
        rep = query_one("SELECT id, status FROM reports WHERE report_code = %s", (code,))
        assert rep["status"] == "assigned"
        task = query_one("SELECT id FROM maintenance_tasks WHERE report_id = %s", (rep["id"],))
        assert task is not None
    client.post("/auth/logout")

    # 3. Staff starts and completes task -> report resolves automatically
    login_as(client, "staff.electric@campusfix.demo")
    r_work = client.post(
        f"/staff/tasks/{task['id']}",
        data={
            "task_status": "completed",
            "work_notes": "Replaced damaged 3-pin wall socket and verified voltage.",
            "materials_used": "1x 16A socket",
        },
        follow_redirects=True,
    )
    assert r_work.status_code == 200
    with app.app_context():
        assert query_one("SELECT status FROM reports WHERE report_code = %s", (code,))["status"] == "resolved"
    client.post("/auth/logout")

    # 4. Original student verifies resolution
    login_as(client, "student.cse@campusfix.demo")
    r_ver = client.post(
        f"/reports/{code}/verify",
        data={"decision": "confirm", "rating": 5, "feedback": "Works safely now."},
        follow_redirects=True,
    )
    assert r_ver.status_code == 200
    with app.app_context():
        assert query_one("SELECT status FROM reports WHERE report_code = %s", (code,))["status"] == "verified"
    client.post("/auth/logout")

    # 5. Admin closes verified report & verifies full audit history length
    login_as(client, "admin@campusfix.demo")
    client.post(f"/admin/reports/{code}/status", data={"new_status": "closed", "remarks": "Closed after verification."})
    with app.app_context():
        rep = query_one("SELECT id, status FROM reports WHERE report_code = %s", (code,))
        assert rep["status"] == "closed"
        hist_cnt = query_one("SELECT COUNT(*) AS cnt FROM report_status_history WHERE report_id = %s", (rep["id"],))["cnt"]
        assert hist_cnt >= 6
