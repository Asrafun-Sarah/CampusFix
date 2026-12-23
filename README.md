# FixPoint
### Campus Issue & Maintenance Management

**Report it. Track it. Resolve it.**

FixPoint is a database-backed campus maintenance platform that brings issue reporting, maintenance coordination, and progress tracking into one place.

Developed as an independent **RUET pilot project**, it provides a structured way for campus users to report infrastructure problems and for maintenance teams to manage and resolve them.

---

## Features

- **Issue reporting** — Submit reports with descriptions, locations, categories, and optional image attachments.
- **Report tracking** — Follow reports through a structured maintenance workflow.
- **Work assignment** — Assign maintenance tasks to relevant departments and staff.
- **Maintenance coordination** — Record progress, work notes, and resolution details.
- **Resolution verification** — Support resolution review and reporter feedback.
- **Duplicate detection** — Identify potentially duplicate reports.
- **Operational analytics** — Monitor overdue, recurring, and other maintenance issues.
- **Bilingual interface** — Use the application in English or Bangla.

## User roles

| Role | Main capabilities |
|---|---|
| Public visitors | Browse public issues and track reports |
| Students and registered users | Submit and follow reports |
| Faculty members | Report and track campus issues |
| Maintenance staff | Manage assigned work and update progress |
| Administrators | Manage users, reports, assignments, and analytics |

Access to private information and administrative operations is controlled through backend authorization.

## Technology stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| Database | PostgreSQL |
| Database access | psycopg 3, psycopg-pool |
| Frontend | HTML, CSS, JavaScript, Jinja2 |
| File storage | Local / S3-compatible object storage |
| Hosting | Render |
| Managed database | Neon PostgreSQL |
| Testing | pytest |

## Architecture

```text
             Campus Users
                  |
                  v
          Flask Application
                  |
        +---------+---------+
        |         |         |
        v         v         v
      Routes  Security  Templates
        |
        v
   Repositories
        |
        v
    PostgreSQL
        |
   +----+-----+
   |          |
   v          v
 Reports   Analytics
```

The application uses a layered structure that separates routes, repositories, templates, security utilities, and database operations.

## Project structure

```text
FixPoint/
├── app/
│   ├── repositories/
│   ├── routes/
│   ├── templates/
│   ├── static/
│   └── translations/
├── database/
│   ├── schema/
│   ├── seeds/
│   └── queries/
├── docs/
├── tests/
├── .env.example
├── requirements.txt
├── run.py
└── README.md
```

## Run locally

**Requirements:** Python 3.11+, PostgreSQL, and Git.

```bash
git clone https://github.com/Asrafun-Sarah/CampusFix.git FixPoint
cd FixPoint

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
```

Configure `.env` with your local PostgreSQL connection details and a secure, unique `SECRET_KEY`.

Initialize a new local development database:

```bash
python database/init_db.py
```

Start the application:

```bash
python run.py
```

Open **http://127.0.0.1:5001**

> Database initialization is intended for a new local development database. Never use destructive reset options on production data.

## Testing

Run the automated test suite:

```bash
python -m pytest -q
```

Use a dedicated test database rather than a database containing important production data.

## Security

The application includes:

- Password hashing and session-based authentication.
- Backend-enforced role-based access control.
- CSRF protection for state-changing requests.
- Parameterized SQL queries.
- Rate-limiting support.
- File-upload validation and UUID-based filenames.
- Restricted access to private report information.
- Production configuration requiring a strong secret key.

## Documentation

| Guide | Description |
|---|---|
| [Database Guide](docs/database_guide.md) | Schema execution and database setup |
| [ER Diagram](docs/er_diagram.md) | Database relationships and normalization |
| [API Reference](docs/api_docs.md) | Available API endpoints |
| [SQL Showcase](docs/sql_showcase.md) | Analytical SQL examples |

## Project status

**Deployed pilot project.** The application is hosted on Render, uses Neon PostgreSQL for its database, and supports S3-compatible object storage for uploaded files.

Demonstration accounts and sample records are synthetic. They do not represent official RUET users, infrastructure inventories, or maintenance statistics.

FixPoint is an independent academic project, not an official RUET platform or university-authorized service.