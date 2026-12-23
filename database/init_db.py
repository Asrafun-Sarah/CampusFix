"""Initialize the CampusFix PostgreSQL database: schema, functions, views, and demo seeds.

Usage:
    python database/init_db.py
    python database/init_db.py --reset   # Drops & recreates public schema objects (DEV ONLY)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

import os
import psycopg
from psycopg.rows import dict_row
from app.security import hash_password

SCHEMA_DIR = ROOT / "database" / "schema"
SEEDS_DIR = ROOT / "database" / "seeds"

SCHEMA_FILES = [
    "001_tables.sql",
    "002_indexes.sql",
    "003_functions_triggers.sql",
    "004_views.sql",
    "005_public_security.sql",
    "006_privacy_hardening.sql",
    "007_student_verification.sql",
    "008_department_classification.sql",
]


def run_sql_file(cur: psycopg.Cursor, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    cur.execute(sql)
    print(f"  [OK] Applied {path.relative_to(ROOT)}")


def seed_demo_users_and_reports(cur: psycopg.Cursor) -> None:
    """Seed clearly labeled demo accounts and realistic campus maintenance reports."""
    cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE is_demo_data = TRUE")
    if cur.fetchone()["cnt"] > 0:
        print("  [SKIP] Demo users/reports already seeded.")
        return

    demo_pw_hash = hash_password("DemoPass123!")

    def role_id(code: str) -> int:
        cur.execute("SELECT id FROM roles WHERE code = %s", (code,))
        return cur.fetchone()["id"]

    def dept_id(code: str) -> int:
        cur.execute("SELECT id FROM departments WHERE code = %s", (code,))
        return cur.fetchone()["id"]

    def cat_id(code: str) -> int:
        cur.execute("SELECT id FROM issue_categories WHERE code = %s", (code,))
        return cur.fetchone()["id"]

    def loc_info(bcode: str, room_code: str) -> dict:
        cur.execute(
            """
            SELECT l.id, l.building_id, l.department_id
            FROM locations l
            JOIN buildings b ON b.id = l.building_id
            WHERE b.code = %s AND l.room_code = %s
            """,
            (bcode, room_code),
        )
        return cur.fetchone()

    users_spec = [
        ("CampusFix Admin (Demo)", "admin@campusfix.demo", "ADM-001", "admin", "ADMIN", "01700-000001"),
        ("Tariqul Hasan (Demo)", "staff.electric@campusfix.demo", "STF-101", "staff", "ELEC", "01700-000101"),
        ("Mizanur Rahman (Demo)", "staff.plumb@campusfix.demo", "STF-102", "staff", "PLUMB", "01700-000102"),
        ("Kamrul Islam (Demo)", "staff.maint@campusfix.demo", "STF-103", "staff", "MAINT", "01700-000103"),
        ("Dr. Anika Tabassum (Demo)", "faculty.cse@campusfix.demo", "FAC-201", "teacher", "CSE", "01700-000201"),
        ("Rafiqul Karim (Demo)", "student.cse@campusfix.demo", "2103001", "student", "CSE", "01700-000301"),
        ("Nusrat Jahan (Demo)", "student.eee@campusfix.demo", "2101014", "student", "EEE", "01700-000302"),
    ]

    user_ids: dict[str, int] = {}
    for full_name, email, univ_id, rcode, dcode, phone in users_spec:
        cur.execute(
            """
            INSERT INTO users (full_name, email, university_id, password_hash, role_id, department_id, phone, is_demo_data)
            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (full_name, email, univ_id, demo_pw_hash, role_id(rcode), dept_id(dcode), phone),
        )
        user_ids[email] = cur.fetchone()["id"]

    now = datetime.now(timezone.utc)
    reports_spec = [
        # (title, desc, cat, bcode, room, reporter_email, severity, age_days, target_status, staff_email, assign_dept, remarks, rating)
        (
            "Ceiling fan sparking in CSE Room 101",
            "Front-left ceiling fan emits intermittent sparks and hums loudly when switched to speed 4. Needs urgent electrical inspection.",
            "electrical", "AB-1", "101", "student.cse@campusfix.demo", "critical", 2,
            "in_progress", "staff.electric@campusfix.demo", "ELEC",
            "Breaker isolated; replacement capacitor and bearing ordered.", None,
        ),
        (
            "Two tube lights flickering in CSE Room 101",
            "Overhead LED tube lights above row 3 flicker constantly during afternoon lectures.",
            "electrical", "AB-1", "101", "faculty.cse@campusfix.demo", "medium", 4,
            "under_review", None, None,
            "Under review — checking against existing electrical ticket in Room 101.", None,
        ),
        (
            "Broken water tap leaking continuously in 2nd Floor Washroom",
            "Third sink tap handle snapped off and water drains constantly onto the floor, causing slip hazard.",
            "plumbing", "AB-1", "WR-2M", "student.cse@campusfix.demo", "high", 5,
            "resolved", "staff.plumb@campusfix.demo", "PLUMB",
            "Replaced brass spindle tap and resealed joint with PTFE tape.", None,
        ),
        (
            "Pipe seepage near 2nd Floor Washroom wall",
            "Damp patch and slow water seepage visible along the outer corner wall beside the sinks.",
            "plumbing", "AB-1", "WR-2M", "student.eee@campusfix.demo", "medium", 14,
            "closed", "staff.plumb@campusfix.demo", "PLUMB",
            "Replaced cracked elbow joint and dried wall plaster.", 5,
        ),
        (
            "Six damaged student benches in Lecture Room 204",
            "Weld joints on the desk frames are loose and two tabletop planks are cracked.",
            "furniture", "AB-1", "204", "faculty.cse@campusfix.demo", "medium", 7,
            "assigned", "staff.maint@campusfix.demo", "MAINT",
            "Assigned to carpentry & welding team for scheduled weekend repair.", None,
        ),
        (
            "Workstation #7 power bench unresponsive in Lab 3",
            "Bench socket strip trips immediately when oscilloscope and PC are powered together.",
            "laboratory", "AB-1", "LAB-3", "faculty.cse@campusfix.demo", "high", 6,
            "in_progress", "staff.electric@campusfix.demo", "ELEC",
            "Testing earth leakage circuit breaker and power strip wiring.", None,
        ),
        (
            "Air conditioner drain leaking onto Reading Hall aisle",
            "AC unit near window bay 4 drips water steadily onto the walkway during heavy use.",
            "plumbing", "CLIB", "READ-2", "student.eee@campusfix.demo", "medium", 9,
            "verified", "staff.plumb@campusfix.demo", "PLUMB",
            "Cleared condensate drain line and flushed trap.", 4,
        ),
        (
            "Loose floor tiles on 3rd Floor Corridor",
            "Four ceramic tiles near the staircase landing have shifted and rattle when walked over.",
            "infrastructure", "AB-2", "COR-3", "student.eee@campusfix.demo", "high", 10,
            "submitted", None, None,
            "", None,
        ),
        (
            "Door closer broken on EEE Classroom 112",
            "Main door slams shut loudly and fails to latch properly during classes.",
            "furniture", "AB-2", "112", "student.eee@campusfix.demo", "low", 18,
            "closed", "staff.maint@campusfix.demo", "MAINT",
            "Installed replacement hydraulic door closer.", 5,
        ),
        (
            "Pothole and waterlogging on North Academic Walkway",
            "Brick edging collapsed creating a wide puddle across the pedestrian walkway after rain.",
            "infrastructure", "ROAD", "PATH-N", "student.cse@campusfix.demo", "high", 8,
            "assigned", "staff.maint@campusfix.demo", "CE",
            "Assigned to civil repair crew for brick leveling and drainage check.", None,
        ),
        (
            "Washroom exhaust fan not working on Ground Floor",
            "Exhaust fan stays stopped even when wall switch is turned on, leading to poor ventilation.",
            "sanitation", "CLIB", "WR-G", "student.cse@campusfix.demo", "medium", 3,
            "submitted", None, None,
            "", None,
        ),
        (
            "Projector screen motor jammed in ME Seminar Room 305",
            "Motorized screen stops halfway and makes a grinding noise.",
            "other", "AB-3", "305", "faculty.cse@campusfix.demo", "low", 12,
            "resolved", "staff.maint@campusfix.demo", "MAINT",
            "Realigned roller track and lubricated end-stop switch.", None,
        ),
        (
            "Bench fan switch plate cracked in Power Systems Lab 1",
            "Plastic switch box cover is broken exposing live terminal screw near student bench.",
            "electrical", "AB-2", "ELAB-1", "student.eee@campusfix.demo", "critical", 4,
            "assigned", "staff.electric@campusfix.demo", "ELEC",
            "Overdue safety ticket awaiting confirmation from electrical unit.", None,
        ),
        (
            "Duplicate-style fan noise complaint in CSE Room 101",
            "Ceiling fan at front left of room 101 makes loud buzzing sound and wobbles.",
            "electrical", "AB-1", "101", "student.eee@campusfix.demo", "high", 1,
            "submitted", None, None,
            "", None,
        ),
    ]

    admin_id = user_ids["admin@campusfix.demo"]
    created_ids: list[int] = []

    for (
        title, desc, cat, bcode, room, rep_email, severity, age_days,
        target_status, staff_email, assign_dept, remarks, rating
    ) in reports_spec:
        loc = loc_info(bcode, room)
        created_at = now - timedelta(days=age_days)
        cur.execute(
            """
            INSERT INTO reports (
                title, description, category_id, building_id, department_id,
                location_id, reporter_id, severity, is_public, is_demo_data, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE, TRUE, %s)
            RETURNING id, report_code
            """,
            (
                title, desc, cat_id(cat), loc["building_id"], loc["department_id"],
                loc["id"], user_ids[rep_email], severity, created_at,
            ),
        )
        row = cur.fetchone()
        rid = row["id"]
        created_ids.append(rid)

        # Build valid lifecycle progression using the stored function
        path: list[str] = []
        if target_status == "under_review":
            path = ["under_review"]
        elif target_status == "assigned":
            path = ["under_review", "assigned"]
        elif target_status == "in_progress":
            path = ["under_review", "assigned", "in_progress"]
        elif target_status == "resolved":
            path = ["under_review", "assigned", "in_progress", "resolved"]
        elif target_status == "verified":
            path = ["under_review", "assigned", "in_progress", "resolved", "verified"]
        elif target_status == "closed":
            path = ["under_review", "assigned", "in_progress", "resolved", "verified", "closed"]

        if staff_email or assign_dept:
            cur.execute(
                """
                INSERT INTO report_assignments (
                    report_id, assigned_to_user_id, assigned_department_id,
                    assigned_by, due_at, is_active, notes
                )
                VALUES (%s, %s, %s, %s, %s, TRUE, %s)
                RETURNING id
                """,
                (
                    rid,
                    user_ids[staff_email] if staff_email else None,
                    dept_id(assign_dept) if assign_dept else None,
                    admin_id,
                    created_at + timedelta(days=2),
                    remarks or "Demo assignment",
                ),
            )
            assignment_id = cur.fetchone()["id"]
            if staff_email:
                t_status = (
                    "completed" if target_status in ("resolved", "verified", "closed")
                    else "in_progress" if target_status == "in_progress"
                    else "pending"
                )
                cur.execute(
                    """
                    INSERT INTO maintenance_tasks (
                        report_id, assignment_id, assigned_staff_id, task_title,
                        work_notes, task_status, started_at, completed_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        rid, assignment_id, user_ids[staff_email],
                        f"Inspect & resolve: {title[:90]}",
                        remarks or "Initial site assessment pending.",
                        t_status,
                        created_at + timedelta(hours=6) if t_status != "pending" else None,
                        created_at + timedelta(days=1) if t_status == "completed" else None,
                    ),
                )

        for step in path:
            actor = (
                user_ids[staff_email]
                if step in ("in_progress", "resolved") and staff_email
                else user_ids[rep_email] if step == "verified"
                else admin_id
            )
            cur.execute(
                "SELECT * FROM fn_transition_report_status(%s, %s, %s, %s)",
                (rid, step, actor, remarks if step == path[-1] else f"Moved to {step.replace('_', ' ')} (demo)."),
            )

        if rating is not None:
            cur.execute(
                """
                INSERT INTO resolution_verifications (report_id, verified_by, is_confirmed, rating, feedback)
                VALUES (%s, %s, TRUE, %s, %s)
                """,
                (rid, user_ids[rep_email], rating, "Fix confirmed during demo verification."),
            )

        # Add one public comment & one internal note on selected reports
        if target_status == "in_progress":
            cur.execute(
                "INSERT INTO comments (report_id, author_id, body, is_internal) VALUES (%s, %s, %s, FALSE)",
                (rid, user_ids[staff_email] if staff_email else admin_id, "Team visited the room and ordered replacement parts."),
            )
            cur.execute(
                "INSERT INTO comments (report_id, author_id, body, is_internal) VALUES (%s, %s, %s, TRUE)",
                (rid, admin_id, "Internal note: verify breaker load balancing after replacement."),
            )

    # Link the demo duplicate pair (report 14 vs report 1) for admin duplicate review UI
    if len(created_ids) >= 14:
        cur.execute(
            """
            INSERT INTO duplicate_links (report_id, matched_report_id, similarity_score, review_status, notes)
            VALUES (%s, %s, 78.50, 'pending', 'Auto-flagged candidate: same room, electrical category, similar fan issue.')
            ON CONFLICT DO NOTHING
            """,
            (created_ids[13], created_ids[0]),
        )

    # Run overdue escalation sweep so demo overdue reports appear immediately
    cur.execute("SELECT fn_flag_overdue_reports() AS escalated_count")
    escalated = cur.fetchone()["escalated_count"]
    print(f"  [OK] Seeded {len(users_spec)} demo users, {len(reports_spec)} demo reports ({escalated} auto-escalated).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize CampusFix PostgreSQL database.")
    parser.add_argument("--reset", action="store_true", help="Drop all CampusFix objects before recreating (DEV ONLY).")
    parser.add_argument("--no-demo", action="store_true", help="Skip seeding demo users and sample reports.")
    args = parser.parse_args()

    dsn = os.getenv("DATABASE_URL", "postgresql://campusfix_user:campusfix_dev@localhost:5432/campusfix")
    print(f"Connecting to PostgreSQL: {dsn.split('@')[-1]}")

    with psycopg.connect(dsn, row_factory=dict_row, autocommit=False) as conn:
        with conn.cursor() as cur:
            if args.reset:
                print("Resetting public schema...")
                cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")

            print("Applying schema files...")
            for filename in SCHEMA_FILES:
                run_sql_file(cur, SCHEMA_DIR / filename)

            print("Applying reference seed data...")
            run_sql_file(cur, SEEDS_DIR / "001_reference_data.sql")

            if not args.no_demo:
                print("Seeding clearly labeled demo users and reports...")
                seed_demo_users_and_reports(cur)

        conn.commit()
    print("Database initialization complete!")


if __name__ == "__main__":
    main()
