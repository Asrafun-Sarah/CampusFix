"""Role-based access control (RBAC) tests verifying backend authorization."""

from tests.conftest import login_as


def test_anonymous_cannot_access_protected_routes(client):
    assert client.get("/reports/new").status_code == 302
    assert client.get("/reports/mine").status_code == 302
    assert client.get("/staff/tasks").status_code == 302
    assert client.get("/admin/").status_code == 302
    assert client.get("/api/v1/reports/check-duplicates?location_id=1&category_id=1").status_code == 401


def test_student_blocked_from_staff_and_admin(client):
    resp = login_as(client, "student.cse@campusfix.demo")
    assert resp.status_code == 302

    assert client.get("/reports/mine").status_code == 200
    assert client.get("/staff/tasks").status_code == 403
    assert client.get("/admin/").status_code == 403
    assert client.get("/admin/analytics").status_code == 403
    assert client.get("/admin/users").status_code == 403


def test_staff_allowed_tasks_but_blocked_from_admin(client):
    resp = login_as(client, "staff.electric@campusfix.demo")
    assert resp.status_code == 302

    assert client.get("/staff/tasks").status_code == 200
    assert client.get("/admin/").status_code == 403
    assert client.get("/admin/master-data").status_code == 403


def test_admin_can_access_all_console_pages(client):
    resp = login_as(client, "admin@campusfix.demo")
    assert resp.status_code == 302

    for path in (
        "/admin/",
        "/admin/reports",
        "/admin/duplicates",
        "/admin/escalations",
        "/admin/analytics",
        "/admin/master-data",
        "/admin/users",
        "/staff/tasks",
    ):
        assert client.get(path).status_code == 200, f"Expected 200 for {path}"
