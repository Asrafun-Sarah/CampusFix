-- CampusFix Seed Data: 001_reference_data.sql
-- IMPORTANT: Departments, buildings, locations, and SLA durations below are
-- CONFIGURABLE DEMONSTRATION RECORDS (is_demo_data = TRUE).
-- They are NOT official RUET maintenance policies or verified inventories.

-- Roles (system constants)
INSERT INTO roles (code, name, description) VALUES
    ('student', 'Student / General User', 'Can submit maintenance reports, upload photos, track own reports, view public issues, and verify resolutions.'),
    ('teacher', 'Teacher / Faculty Member', 'Faculty member with reporting, tracking, and public maintenance visibility privileges.'),
    ('staff',   'Maintenance Staff', 'Can view assigned tasks, update work progress, log internal repair notes, and record resolutions.'),
    ('admin',   'Administrator', 'Full system access: triage reports, assign staff, manage priorities, duplicates, escalations, master data, users, and analytics.')
ON CONFLICT (code) DO NOTHING;

-- Demo Departments (pilot-flagged for initial rollout illustration)
INSERT INTO departments (code, name, is_pilot, is_demo_data, is_active) VALUES
    ('CSE',   'Computer Science & Engineering (Demo)', TRUE,  TRUE, TRUE),
    ('EEE',   'Electrical & Electronic Engineering (Demo)', TRUE, TRUE, TRUE),
    ('ME',    'Mechanical Engineering (Demo)', FALSE, TRUE, TRUE),
    ('CE',    'Civil Engineering (Demo)', FALSE, TRUE, TRUE),
    ('MAINT', 'Central Maintenance Office (Demo)', TRUE, TRUE, TRUE),
    ('ELEC',  'Electrical Maintenance Unit (Demo)', TRUE, TRUE, TRUE),
    ('PLUMB', 'Plumbing & Water Supply Unit (Demo)', FALSE, TRUE, TRUE),
    ('ADMIN', 'University Estate Administration (Demo)', FALSE, TRUE, TRUE)
ON CONFLICT (code) DO NOTHING;

-- Issue Categories (with English & Bangla labels)
INSERT INTO issue_categories (code, name_en, name_bn, description, default_department_id) VALUES
    ('electrical',     'Electrical',     'বৈদ্যুতিক',       'Fans, lights, switches, sockets, circuit breakers, wiring, and power supply issues.', (SELECT id FROM departments WHERE code = 'ELEC')),
    ('plumbing',       'Plumbing',       'প্লাম্বিং',       'Water supply, leaking pipes, taps, pumps, overhead tanks, and drainage issues.', (SELECT id FROM departments WHERE code = 'PLUMB')),
    ('furniture',      'Furniture',      'আসবাবপত্র',       'Damaged desks, chairs, benches, lecterns, cabinets, doors, and windows.', (SELECT id FROM departments WHERE code = 'MAINT')),
    ('laboratory',     'Laboratory',     'ল্যাবরেটরি',      'Faulty lab instruments, workstations, power benches, ventilation, and safety gear.', (SELECT id FROM departments WHERE code = 'CSE')),
    ('infrastructure', 'Infrastructure', 'অবকাঠামো',        'Roads, pathways, roofs, ceilings, walls, ramps, and structural damage.', (SELECT id FROM departments WHERE code = 'CE')),
    ('sanitation',     'Sanitation',     'স্যানিটেশন',       'Washroom cleanliness, broken fixtures, drainage odors, and hygiene supplies.', (SELECT id FROM departments WHERE code = 'PLUMB')),
    ('other',          'Other',          'অন্যান্য',        'Any other campus facility or maintenance issue not listed above.', (SELECT id FROM departments WHERE code = 'MAINT'))
ON CONFLICT (code) DO NOTHING;

-- Demo Buildings
INSERT INTO buildings (code, name, zone, floors, is_demo_data) VALUES
    ('AB-1', 'Academic Building 1 (Demo)', 'Academic Zone', 4, TRUE),
    ('AB-2', 'Academic Building 2 (Demo)', 'Academic Zone', 4, TRUE),
    ('AB-3', 'Academic Building 3 (Demo)', 'Academic Zone', 5, TRUE),
    ('CLIB', 'Central Library Building (Demo)', 'Central Zone', 3, TRUE),
    ('AUD',  'Auditorium & Seminar Complex (Demo)', 'Central Zone', 2, TRUE),
    ('ROAD', 'Campus Roads & Outdoor Pathways (Demo)', 'Outdoor Zone', 1, TRUE)
ON CONFLICT (code) DO NOTHING;

-- Demo Locations
INSERT INTO locations (building_id, department_id, room_code, label, floor_number, location_type, is_demo_data) VALUES
    ((SELECT id FROM buildings WHERE code = 'AB-1'), (SELECT id FROM departments WHERE code = 'CSE'), '101', 'CSE Classroom 101', 1, 'classroom', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-1'), (SELECT id FROM departments WHERE code = 'CSE'), '204', 'CSE Lecture Room 204', 2, 'classroom', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-1'), (SELECT id FROM departments WHERE code = 'CSE'), 'LAB-3', 'Software Engineering Lab 3', 3, 'laboratory', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-1'), NULL, 'WR-2M', '2nd Floor East Washroom', 2, 'washroom', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-2'), (SELECT id FROM departments WHERE code = 'EEE'), '112', 'EEE Classroom 112', 1, 'classroom', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-2'), (SELECT id FROM departments WHERE code = 'EEE'), 'ELAB-1', 'Power Systems Lab 1', 2, 'laboratory', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-2'), NULL, 'COR-3', '3rd Floor Main Corridor', 3, 'corridor', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-3'), (SELECT id FROM departments WHERE code = 'ME'), '305', 'ME Seminar Room 305', 3, 'classroom', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AB-3'), (SELECT id FROM departments WHERE code = 'CE'), 'STR-LAB', 'Concrete & Structures Lab', 1, 'laboratory', TRUE),
    ((SELECT id FROM buildings WHERE code = 'CLIB'), NULL, 'READ-2', '2nd Floor Reading Hall', 2, 'hall', TRUE),
    ((SELECT id FROM buildings WHERE code = 'CLIB'), NULL, 'WR-G', 'Ground Floor Washroom', 0, 'washroom', TRUE),
    ((SELECT id FROM buildings WHERE code = 'AUD'),  NULL, 'HALL-A', 'Main Auditorium Hall', 1, 'hall', TRUE),
    ((SELECT id FROM buildings WHERE code = 'ROAD'), NULL, 'PATH-N', 'North Academic Walkway', 0, 'road', TRUE),
    ((SELECT id FROM buildings WHERE code = 'ROAD'), NULL, 'GATE-W', 'West Connector Road', 0, 'road', TRUE)
ON CONFLICT (building_id, room_code) DO NOTHING;

-- Configurable Demo SLA Policies (hours) — placeholder values for testing escalation
INSERT INTO sla_policies (category_id, severity, response_hours, resolution_hours)
SELECT
    c.id,
    s.severity,
    s.response_hours,
    s.resolution_hours
FROM issue_categories c
CROSS JOIN (
    VALUES
        ('low',      24, 168),
        ('medium',   12, 72),
        ('high',      4, 24),
        ('critical',  1, 8)
) AS s(severity, response_hours, resolution_hours)
ON CONFLICT (category_id, severity) DO NOTHING;
