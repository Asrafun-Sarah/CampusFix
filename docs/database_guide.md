# Database Guide & pgAdmin 4 Setup

## Schema Execution Order

Run these SQL scripts in order (or simply run `python database/init_db.py`):

1. `database/schema/001_tables.sql` — 16 normalized tables, sequence, PK/FK/UNIQUE/CHECK constraints
2. `database/schema/002_indexes.sql` — B-tree, partial unique, partial overdue, GIN full-text, optional `pg_trgm` indexes
3. `database/schema/003_functions_triggers.sql` — stored functions and triggers
4. `database/schema/004_views.sql` — `v_report_summary`, `v_public_dashboard_stats`, `v_overdue_reports`, `v_recurring_issues`
5. `database/seeds/001_reference_data.sql` — roles, categories, configurable demo catalog

## Using pgAdmin 4

1. Open **pgAdmin 4** and connect to your local PostgreSQL server (`localhost:5432`).
2. Right-click **Login/Group Roles → Create → Login/Group Role…**
   - Name: `campusfix_user`
   - Privileges: enable *Can login?*
   - Definition: set a strong password.
3. Right-click **Databases → Create → Database…**
   - Database: `campusfix`
   - Owner: `campusfix_user`
4. Select `campusfix`, open **Tools → Query Tool**, and inspect:
   - Tables under `Schemas → public → Tables`
   - Views under `Schemas → public → Views`
   - Functions under `Schemas → public → Functions`
   - Triggers under `reports → Triggers`
5. Paste queries from `database/queries/analytics.sql` into the Query Tool to run reports and `EXPLAIN ANALYZE` plans.

## Core Stored Functions & Triggers

| Object | Type | Purpose |
| :--- | :--- | :--- |
| `fn_generate_report_code()` | Function | Generates unique `CF-YYYY-NNNNN` tracking IDs from `report_code_seq` |
| `fn_calculate_priority_score()` | Function | Computes score from severity, safety category, and 90-day recurring history |
| `fn_reports_before_insert()` | Trigger | Populates `report_code`, SLA `due_at`, `priority_score`, and `priority_level` |
| `fn_reports_initial_history()` | Trigger | Inserts the initial `NULL → submitted` audit trail row |
| `fn_assignment_deactivate_prev()` | Trigger | Marks any prior active assignment inactive on reassignment |
| `fn_transition_report_status()` | Function | Transactional state-machine check + update + audit log + notifications |
| `fn_find_potential_duplicates()` | Function | Scores similar reports using `pg_trgm` (with SQL fallback) |
| `fn_flag_overdue_reports()` | Function | Marks overdue reports escalated and notifies active admins |
