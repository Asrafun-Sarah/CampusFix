from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

import os
import psycopg
from psycopg.rows import dict_row

from app import create_app
from app.security import hash_password

PASSWORD = "DemoPass123!"

ECE_STUDENT_COUNT = 12

CATEGORY_REPORTS = [
    ("electrical", "Unstable electrical outlet in the sample room",
     "The outlet appears to have an intermittent connection and requires inspection."),
    ("laboratory", "Laboratory equipment power connection issue",
     "A power connection in the demonstration laboratory appears unreliable."),
    ("furniture", "Damaged classroom desk requires repair",
     "A classroom desk has a damaged support and needs maintenance."),
    ("infrastructure", "Ceiling leakage observed in the sample room",
     "Water marks and signs of leakage have appeared near the ceiling."),
    ("sanitation", "Washroom water supply problem",
     "The water supply in the demonstration facility requires inspection."),
    ("plumbing", "Water tap leakage in the sample facility",
     "A tap continues to leak after being closed and requires repair."),
    ("other", "Damaged notice board requires attention",
     "The notice board is loose and should be inspected for safe use."),
]

def main():
    app = create_app()
    database_url = app.config.get("DATABASE_URL") or os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")

    password_hash = hash_password(PASSWORD)

    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:

            # Resolve required reference records.
            cur.execute("SELECT id FROM roles WHERE code = 'student'")
            role = cur.fetchone()
            if not role:
                raise RuntimeError("Student role was not found.")

            cur.execute("""
                SELECT id, code, name
                FROM departments
                WHERE is_active = TRUE AND is_academic = TRUE
                ORDER BY code
            """)
            departments = {row["code"]: row for row in cur.fetchall()}

            if "ECE" not in departments:
                raise RuntimeError("ECE academic department was not found.")

            cur.execute("""
                SELECT id FROM buildings
                WHERE code = 'AB-3' AND is_active = TRUE
            """)
            building = cur.fetchone()
            if not building:
                raise RuntimeError("Demo building AB-3 was not found.")

            cur.execute("""
                SELECT id, code FROM issue_categories
                WHERE is_active = TRUE
            """)
            categories = {row["code"]: row["id"] for row in cur.fetchall()}

            for code, _, _ in CATEGORY_REPORTS:
                if code not in categories:
                    raise RuntimeError(f"Required issue category missing: {code}")

            # Prepare locations. All are explicitly demonstration locations.
            location_specs = {}

            for code, dept in departments.items():
                if code == "ECE":
                    location_specs[code] = [
                        ("ECE-D24-101", "ECE Sample Classroom 101 (Demo)", 1, "classroom"),
                        ("ECE-D24-L1", "ECE Sample Laboratory 1 (Demo)", 2, "laboratory"),
                        ("ECE-D24-204", "ECE Sample Classroom 204 (Demo)", 2, "classroom"),
                    ]
                else:
                    location_specs[code] = [
                        (
                            f"DEMO-{code}-01",
                            f"{dept['name']} Sample Room (Demo)",
                            1,
                            "classroom",
                        )
                    ]

            location_ids = {}

            for code, specs in location_specs.items():
                dept_id = departments[code]["id"]
                location_ids[code] = []

                for room_code, label, floor, location_type in specs:
                    cur.execute("""
                        INSERT INTO locations
                            (building_id, department_id, room_code, label,
                             floor_number, location_type, is_demo_data)
                        VALUES (%s, %s, %s, %s, %s, %s, TRUE)
                        ON CONFLICT (building_id, room_code) DO NOTHING
                    """, (
                        building["id"], dept_id, room_code,
                        label, floor, location_type
                    ))

                    cur.execute("""
                        SELECT id, is_demo_data
                        FROM locations
                        WHERE building_id = %s AND room_code = %s
                    """, (building["id"], room_code))
                    location = cur.fetchone()

                    if not location or not location["is_demo_data"]:
                        raise RuntimeError(
                            f"Location conflict with non-demo data: {room_code}"
                        )

                    location_ids[code].append(location["id"])

            # ECE 24 Series is the primary demonstration cohort.
            student_specs = []

            for number in range(1, ECE_STUDENT_COUNT + 1):
                student_specs.append({
                    "code": "ECE",
                    "name": f"ECE 24 Series Demo Student {number:02d}",
                    "email": f"ece24.demo.{number:02d}@campusfix.demo",
                    "university_id": f"DEMO-ECE24-{number:03d}",
                    "number": number,
                })

            # Add one demo student to each other academic department
            # that does not already have a demo student.
            for code, dept in departments.items():
                if code == "ECE":
                    continue

                cur.execute("""
                    SELECT COUNT(*) AS total
                    FROM users u
                    JOIN roles r ON r.id = u.role_id
                    WHERE u.department_id = %s
                      AND u.is_demo_data = TRUE
                      AND r.code = 'student'
                """, (dept["id"],))

                if cur.fetchone()["total"] == 0:
                    student_specs.append({
                        "code": code,
                        "name": f"{dept['name']} Demo Student",
                        "email": f"{code.lower()}.demo.student@campusfix.demo",
                        "university_id": f"DEMO-{code}-001",
                        "number": 1,
                    })

            added_users = 0
            added_reports = 0

            for index, student in enumerate(student_specs):
                code = student["code"]
                dept = departments[code]

                cur.execute("""
                    INSERT INTO users
                        (full_name, email, university_id, password_hash,
                         role_id, department_id, is_demo_data,
                         verification_status)
                    VALUES (%s, %s, %s, %s, %s, %s, TRUE, 'verified')
                    ON CONFLICT (email) DO NOTHING
                """, (
                    student["name"],
                    student["email"],
                    student["university_id"],
                    password_hash,
                    role["id"],
                    dept["id"],
                ))

                account_inserted = cur.rowcount

                cur.execute("""
                    SELECT id, is_demo_data, department_id
                    FROM users WHERE email = %s
                """, (student["email"],))
                user = cur.fetchone()

                if (
                    not user
                    or not user["is_demo_data"]
                    or user["department_id"] != dept["id"]
                ):
                    raise RuntimeError(
                        f"Account conflict; refusing to modify {student['email']}"
                    )

                if account_inserted:
                    added_users += 1

                # Stable title makes report creation repeat-safe.
                category_code, title_suffix, description = CATEGORY_REPORTS[
                    index % len(CATEGORY_REPORTS)
                ]

                report_title = f"{code} Demo Report: {title_suffix}"

                cur.execute("""
                    SELECT id FROM reports
                    WHERE reporter_id = %s
                      AND title = %s
                      AND is_demo_data = TRUE
                """, (user["id"], report_title))

                if cur.fetchone():
                    continue

                room_ids = location_ids[code]
                location_id = room_ids[
                    (student["number"] - 1) % len(room_ids)
                ]

                severity = ("low", "medium", "high")[index % 3]

                cur.execute("""
                    INSERT INTO reports
                        (title, description, category_id, building_id,
                         department_id, location_id, reporter_id,
                         severity, is_public, is_demo_data)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE, TRUE)
                    RETURNING report_code
                """, (
                    report_title,
                    description + " This is illustrative demonstration data.",
                    categories[category_code],
                    building["id"],
                    dept["id"],
                    location_id,
                    user["id"],
                    severity,
                ))

                report = cur.fetchone()
                added_reports += 1
                print(f"  Added {report['report_code']} — {code}")

            conn.commit()

            print("\nDemo cohort expansion completed.")
            print(f"New student accounts: {added_users}")
            print(f"New reports: {added_reports}")
            print(f"ECE 24 Series target: {ECE_STUDENT_COUNT}")
            print(f"Shared demo password: {PASSWORD}")
            print("Existing records were preserved.")

if __name__ == "__main__":
    main()
