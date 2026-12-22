# CampusFix — University Maintenance & Problem Tracking System

**CampusFix** is a database-backed web application for reporting, tracking, assigning, and resolving university infrastructure and maintenance problems.

It is designed as a pilot platform for **Rajshahi University of Engineering & Technology (RUET), Bangladesh**.

The system provides a structured workflow for students, faculty members, maintenance staff, and administrators. It combines role-based access control, a traceable issue lifecycle, PostgreSQL database automation, reporting, and bilingual support.

> **Project status:** Development and local verification are ongoing. Public production deployment is planned. This repository describes the implemented application and does not claim that production deployment is complete.

> **Demonstration data:** Sample departments, buildings, rooms, users, SLA policies, and maintenance statistics may be seeded for development and demonstration. These are illustrative records, not official RUET inventories, policies, or statistics.

---

## 1. Problem Statement

University maintenance issues are often reported through informal channels, making it difficult to:

- Keep track of reported problems and their progress.
- Assign maintenance work to the appropriate department or staff member.
- Identify unresolved, overdue, or recurring problems.
- Maintain a reliable history of decisions and repair activities.
- Inform reporters when an issue changes status.
- Evaluate maintenance performance using organized data.

CampusFix addresses these problems through a centralized reporting and maintenance-management platform.

## 2. Project Objectives

- Provide a structured platform for reporting campus infrastructure problems.
- Allow reporters to follow the progress of their submissions.
- Support assignment and management of maintenance work.
- Maintain a traceable status and activity history.
- Protect private information through role-based authorization.
- Identify overdue and recurring maintenance problems.
- Provide administrators with useful operational analytics.
- Support English and Bangla interfaces.

## 3. Features

### Issue reporting and tracking

- Submit maintenance reports with descriptions and optional image attachments.
- Generate report reference codes.
- Track reports using their reference codes.
- View public issues through the public issue browser.
- Filter and search reports using available report attributes.
- View report status and relevant activity history.

### Maintenance workflow

The application supports a structured report lifecycle:

`Submitted → Under Review → Assigned → In Progress → Resolved → Verified → Closed`

Additional supported outcomes include rejected, cancelled, and reopened reports.

Database functions and application-level workflow operations support controlled status transitions and maintain status history.

### Assignment and maintenance operations

- Assign reports to maintenance staff or departments.
- View assigned work.
- Record maintenance progress and work notes.
- Manage maintenance tasks and their completion.
- Support resolution verification and reporter feedback.

### Administration

- Manage users and roles.
- Manage departments, buildings, locations, categories, and SLA policies.
- Review reports and assignments.
- Review potential duplicate reports.
- Monitor overdue and recurring issues.
- Access administrative dashboards and analytical reports.

### Notifications

In-app notifications support relevant events such as report status changes, assignments, comments, duplicate alerts, and escalations.

### Analytics

The database supports operational analysis, including report summaries, overdue reports, recurring issues, and dashboard statistics.

### Bilingual interface

The application supports:

- English
- Bangla

Users can switch the interface language using the language control.

---

## 4. User Roles and Permissions

CampusFix uses backend-enforced role-based access control.

| Role | Main responsibilities |
|---|---|
| Public visitor | Browse public issues and use public tracking features |
| Registered user / Student | Submit reports, track personal reports, receive notifications, and participate in resolution verification |
| Faculty / Teacher | Submit and track reports and use permitted campus reporting features |
| Maintenance staff | Access assigned work, update maintenance progress, and record relevant work information |
| Administrator | Manage users, reports, assignments, master data, and analytics |

Access to private report information is restricted. Public visibility does not grant access to private reporter information, internal notes, or other protected details.

Administrative and staff privileges must be granted through authorized account management, not public registration.

The exact permissions are enforced by application routes and authorization checks, not merely by hiding interface elements.

---

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| Database | PostgreSQL |
| Database driver | psycopg 3 |
| Connection pooling | psycopg-pool |
| Frontend | HTML5, CSS3, JavaScript |
| Templating | Jinja2 |
| Styling | Custom CSS design system |
| Typography | Inter and Noto Sans Bengali |
| Testing | pytest |
| Configuration | Environment variables and python-dotenv |

The application uses server-rendered templates and a Flask backend rather than requiring a separate frontend framework.

---

## 6. System Architecture

CampusFix follows a layered application architecture.

```text
                  Browser / User
                        |
                        v
              Flask Application
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
        Routes       Security       Templates
          |          & Config       (Jinja2)
          |
          v
      Repositories
          |
          v
    psycopg / Pool
          |
          v
      PostgreSQL
          |
     +----+------------------+
     |                       |
     v                       v
 Tables, Constraints     Views, Functions,
 and Relationships       Triggers and Indexes
```

### Application layers

**Routes — `app/routes/`**

Handle HTTP requests, authentication requirements, authorization, form processing, and responses.

**Repositories — `app/repositories/`**

Separate database operations from route handling. Repository modules manage users, reports, notifications, analytics, catalog data, and workflow operations.

**Application services and configuration — `app/`**

Provide database connections, security utilities, rate limiting, file upload handling, language support, and application configuration.

**Templates — `app/templates/`**

Render the shared layout and the public, authentication, reporting, staff, and administrative interfaces.

**Database — `database/`**

Contains SQL schema definitions, indexes, functions, triggers, views, reference data, and initialization logic.

---

## 7. Database Design

PostgreSQL is the primary data store.

The schema is organized around relational entities and their relationships.

### Core tables

The current schema defines 16 core tables:

| Table | Purpose |
|---|---|
| `roles` | Available application roles |
| `departments` | University departments and maintenance units |
| `users` | Registered users and their role information |
| `buildings` | Campus buildings |
| `locations` | Building-related locations and rooms |
| `issue_categories` | Categories of reported problems |
| `sla_policies` | Service-level targets and policies |
| `reports` | Main maintenance report records |
| `report_status_history` | Report status history |
| `report_assignments` | Staff and department assignments |
| `maintenance_tasks` | Maintenance work records |
| `comments` | Report-related comments and notes |
| `attachments` | Uploaded report and maintenance files |
| `resolution_verifications` | Reporter verification and feedback |
| `notifications` | In-app notification records |
| `duplicate_links` | Relationships between potentially duplicate reports |

### Database integrity

The schema uses:

- Primary keys and foreign keys.
- Unique constraints.
- Check constraints.
- Indexes for common queries.
- Partial unique indexes where appropriate.
- Full-text search indexes.
- Optional trigram indexing when the required PostgreSQL extension is available.

### Functions and triggers

The database includes functions and triggers for operations such as:

- Report reference-code generation.
- Priority-score calculation.
- Initial report history creation.
- Updated timestamp management.
- Assignment management.
- Validating report status transitions.
- Finding potential duplicate reports.
- Identifying overdue reports.

### Views

The reporting layer includes views such as:

- `v_report_summary`
- `v_public_reports`
- `v_public_report_history`
- `v_public_dashboard_stats`
- `v_overdue_reports`
- `v_recurring_issues`

Public-facing views are designed to expose only the information appropriate for public access.

### SQL concepts demonstrated

The database implementation demonstrates practical use of:

- Relational database normalization.
- Joins and subqueries.
- Aggregate functions.
- Common Table Expressions (CTEs).
- Window functions.
- `GROUP BY` and `HAVING`.
- Constraints and indexes.
- Stored functions and triggers.
- Views and transactions.

See the SQL showcase and database documentation for further details.

---

## 8. Project Structure

```text
CampusFix/
│
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── db.py
│   ├── i18n.py
│   ├── rate_limit.py
│   ├── security.py
│   ├── uploads.py
│   │
│   ├── repositories/
│   │   ├── analytics_repo.py
│   │   ├── catalog_repo.py
│   │   ├── notifications_repo.py
│   │   ├── reports_repo.py
│   │   ├── users_repo.py
│   │   └── workflow_repo.py
│   │
│   ├── routes/
│   │   ├── admin.py
│   │   ├── api.py
│   │   ├── auth.py
│   │   ├── public.py
│   │   ├── reports.py
│   │   └── staff.py
│   │
│   ├── templates/
│   │   ├── admin/
│   │   ├── auth/
│   │   ├── errors/
│   │   ├── public/
│   │   ├── reports/
│   │   ├── staff/
│   │   └── base.html
│   │
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   └── img/
│   │
│   └── translations/
│       ├── en.json
│       └── bn.json
│
├── database/
│   ├── schema/
│   │   ├── 001_tables.sql
│   │   ├── 002_indexes.sql
│   │   ├── 003_functions_triggers.sql
│   │   ├── 004_views.sql
│   │   ├── 005_public_security.sql
│   │   └── 006_privacy_hardening.sql
│   ├── seeds/
│   ├── queries/
│   └── init_db.py
│
├── docs/
│   ├── api_docs.md
│   ├── database_guide.md
│   ├── er_diagram.md
│   ├── sql_showcase.md
│   └── screenshots/
│
├── tests/
│   ├── conftest.py
│   ├── test_auth_rbac.py
│   ├── test_db_constraints.py
│   └── test_reports_flow.py
│
├── uploads/
├── .env.example
├── .gitignore
├── requirements.txt
├── run.py
└── README.md
```

Some generated or runtime files are intentionally excluded from version control.

---

## 9. Prerequisites

For local development, install:

- Python 3.11 or newer.
- PostgreSQL 16 or a compatible supported PostgreSQL installation.
- Git.
- A terminal and code editor.

The project has been developed and tested locally using Python 3.13 and PostgreSQL.

---

## 10. Installation and Local Setup

### Step 1 — Clone the repository

```bash
git clone <YOUR-CAMPUSFIX-REPOSITORY-URL>
cd CampusFix
```

Replace the placeholder with the actual GitHub repository URL.

### Step 2 — Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Configure environment variables

Create a local environment file:

```bash
cp .env.example .env
```

Edit `.env` and provide your local PostgreSQL connection details and a unique secret key.

Generate a secret key using:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Never commit the actual `.env` file.

### Step 5 — Create a PostgreSQL database

For example, using `psql`:

```sql
CREATE USER campusfix_user WITH PASSWORD 'replace_with_a_strong_password';
CREATE DATABASE campusfix OWNER campusfix_user;
```

Configure the corresponding connection string in `.env`.

### Step 6 — Initialize the database

For a new local development database:

```bash
python database/init_db.py
```

To initialize without demo users and sample reports:

```bash
python database/init_db.py --no-demo
```

The initializer also loads reference data.

**Important:** `--reset` is destructive and intended for development only. Never use it on a production database or a database containing data that must be preserved.

### Step 7 — Start the application

```bash
python run.py
```

Open:

`http://127.0.0.1:5001`

---

## 11. Environment Configuration

The `.env.example` file documents the supported configuration variables.

| Variable | Purpose |
|---|---|
| `FLASK_APP` | Flask application entry point |
| `FLASK_ENV` | Selects development, testing, or production configuration |
| `SECRET_KEY` | Secret used for session security |
| `DATABASE_URL` | PostgreSQL connection URL |
| `DATABASE_SSLMODE` | Optional PostgreSQL TLS mode override |
| `UPLOAD_FOLDER` | Location used for uploaded files |
| `MAX_CONTENT_LENGTH_MB` | Maximum accepted request size in MB |
| `DEFAULT_LANGUAGE` | Default interface language |
| `SESSION_COOKIE_SECURE` | Secure-cookie setting |
| `SESSION_COOKIE_NAME` | Session cookie name |
| `TRUST_PROXY` | Enables trusted proxy handling |
| `DEMO_BANNER_ENABLED` | Controls the demonstration banner |

### Production configuration

The application provides a `ProductionConfig` that:

- Disables Flask debug mode.
- Enables secure session cookies.
- Enables proxy trust.
- Requires a strong, unique `SECRET_KEY`.

Production deployment must use HTTPS and a secure database connection.

Do not expose secrets in source code, logs, screenshots, or public repository files.

---

## 12. Testing

The project uses pytest.

Activate the virtual environment and run:

```bash
.venv/bin/python -m pytest -q
```

For more detailed test output:

```bash
.venv/bin/python -m pytest -v
```

To check Python syntax:

```bash
.venv/bin/python -m compileall -q app database
```

Tests use the configured testing database settings. Use a dedicated test database rather than a database containing important production data.

The existing test suite covers authentication and role-based access, database constraints, and report workflows. Passing tests does not replace manual end-to-end verification.

---

## 13. Security and Privacy

Security is an important part of the application design.

Implemented protections include:

- Password hashing using Werkzeug.
- Session-based authentication.
- Backend-enforced role-based access control.
- CSRF protection for state-changing requests.
- Parameterized database queries through psycopg.
- Rate-limiting support.
- File upload validation using extension, MIME type, size, and file signatures.
- UUID-based uploaded file names.
- Restricted access to private report information.
- Public-facing database views that omit protected reporter and staff details.
- Production configuration requiring a strong secret key.

### Public and private information

Public visibility of a report does not imply public access to all its associated information.

Private information such as reporter identity, contact details, internal notes, and protected attachments must remain subject to authorization checks.

### Security responsibilities before production

A production deployment must additionally verify:

- All role and object-level permissions.
- Production secret and database configuration.
- HTTPS and secure cookies.
- Database access restrictions and backups.
- Persistent and protected attachment storage.
- Error handling and production logging.
- Administrative account provisioning.
- Removal of development-only demo accounts and credentials.

No system should be considered fully secure solely because its existing automated tests pass.

---

## 14. Deployment

Public deployment is a planned project milestone.

The intended production architecture is:

```text
             Public Users
                  |
                 HTTPS
                  |
                  v
          Hosted Flask Service
                  |
          +-------+-------+
          |               |
          v               v
   Managed PostgreSQL   File Storage
    Persistent Data     Persistent Uploads
```

The production hosting platform must support:

- A Python web service.
- Environment-variable configuration.
- A persistent managed PostgreSQL database.
- Secure database connectivity.
- Persistent file storage for uploaded attachments.
- HTTPS and production process management.

The production server must run with debug mode disabled. A production WSGI server and platform-specific start command will be configured as part of deployment.

Uploaded files must not rely on an ephemeral application filesystem. Persistent disk or external object storage is required.

**Deployment status:** The public production URL, hosting configuration, and production database are not yet documented as completed.

---

## 15. Documentation

Additional project documentation is available in `docs/`:

- [Database Guide](docs/database_guide.md)
- [ER Diagram and Normalization](docs/er_diagram.md)
- [API Documentation](docs/api_docs.md)
- [SQL Showcase](docs/sql_showcase.md)
- [Screenshots](docs/screenshots/)

---

## 16. Future Improvements

Potential future development includes:

- Completing and verifying public production deployment.
- Integrating persistent object storage for attachments.
- Expanding automated authorization and integration tests.
- Improving operational monitoring and error reporting.
- Adding further analytics and maintenance performance indicators.
- Refining the responsive interface and accessibility.
- Adding production backup and recovery procedures.

These items should be treated as future work unless their implementation is explicitly documented elsewhere in the repository.

---

## 17. Project Information

**Project:** CampusFix — University Maintenance & Problem Tracking System
**Institutional context:** RUET Pilot
**Developer:** Asrafun Sarah
**Primary focus:** Database-backed web application development, relational database design, workflow management, and application security.

---

*CampusFix is a pilot project. It is not an official RUET maintenance platform unless formally adopted and authorized by the university.*
