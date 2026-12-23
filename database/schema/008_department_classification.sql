ALTER TABLE departments
ADD COLUMN IF NOT EXISTS is_academic BOOLEAN NOT NULL DEFAULT TRUE;

UPDATE departments
SET is_academic = FALSE
WHERE code IN ('MAINT', 'ELEC', 'PLUMB', 'ADMIN');

UPDATE departments
SET is_academic = TRUE
WHERE code IN ('CSE', 'EEE', 'ME', 'CE');

INSERT INTO departments (code, name, is_pilot, is_demo_data, is_academic)
VALUES
    ('URP', 'Urban & Regional Planning (Demo)', FALSE, TRUE, TRUE),
    ('ARCH', 'Architecture (Demo)', FALSE, TRUE, TRUE),
    ('BECM', 'Building Engineering & Construction Management (Demo)', FALSE, TRUE, TRUE),
    ('ETE', 'Electronics & Telecommunication Engineering (Demo)', FALSE, TRUE, TRUE),
    ('ECE', 'Electrical & Computer Engineering (Demo)', TRUE, TRUE, TRUE),
    ('IPE', 'Industrial & Production Engineering (Demo)', FALSE, TRUE, TRUE),
    ('CME', 'Ceramic & Metallurgical Engineering (Demo)', FALSE, TRUE, TRUE),
    ('MTE', 'Mechatronics Engineering (Demo)', FALSE, TRUE, TRUE),
    ('CHE', 'Chemical Engineering (Demo)', FALSE, TRUE, TRUE),
    ('MSE', 'Materials Science & Engineering (Demo)', FALSE, TRUE, TRUE)
ON CONFLICT (code) DO NOTHING;
