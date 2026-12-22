# CampusFix — ER Diagram & Normalization Rationale

## Entity-Relationship Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : "assigns"
    DEPARTMENTS ||--o{ USERS : "belongs to"
    DEPARTMENTS ||--o{ LOCATIONS : "oversees"
    DEPARTMENTS ||--o{ ISSUE_CATEGORIES : "default handler"
    DEPARTMENTS ||--o{ REPORTS : "area/dept"
    DEPARTMENTS ||--o{ REPORT_ASSIGNMENTS : "assigned dept"

    BUILDINGS ||--o{ LOCATIONS : "contains"
    BUILDINGS ||--o{ REPORTS : "located in"
    LOCATIONS ||--o{ REPORTS : "specific room"

    ISSUE_CATEGORIES ||--o{ SLA_POLICIES : "defines SLA"
    ISSUE_CATEGORIES ||--o{ REPORTS : "classifies"

    USERS ||--o{ REPORTS : "submits"
    USERS ||--o{ REPORT_STATUS_HISTORY : "updates"
    USERS ||--o{ REPORT_ASSIGNMENTS : "assigned staff/by"
    USERS ||--o{ MAINTENANCE_TASKS : "executes"
    USERS ||--o{ COMMENTS : "authors"
    USERS ||--o{ ATTACHMENTS : "uploads"
    USERS ||--o{ RESOLUTION_VERIFICATIONS : "verifies"
    USERS ||--o{ NOTIFICATIONS : "receives"

    REPORTS ||--o{ REPORT_STATUS_HISTORY : "tracks lifecycle"
    REPORTS ||--o{ REPORT_ASSIGNMENTS : "assigned via"
    REPORT_ASSIGNMENTS ||--o{ MAINTENANCE_TASKS : "spawns"
    REPORTS ||--o{ MAINTENANCE_TASKS : "work items"
    REPORTS ||--o{ COMMENTS : "discusses"
    REPORTS ||--o{ ATTACHMENTS : "photos"
    REPORTS ||--o{ RESOLUTION_VERIFICATIONS : "verified by"
    REPORTS ||--o{ NOTIFICATIONS : "emits"
    REPORTS ||--o{ DUPLICATE_LINKS : "source"
    REPORTS ||--o{ DUPLICATE_LINKS : "matched"
```

## Normalization Decisions (3NF)

1. **Separated lookup tables** (`roles`, `departments`, `buildings`, `locations`, `issue_categories`, `sla_policies`) eliminate repeated strings and prevent update anomalies when a department name, room label, or SLA policy changes.
2. **Unique compound constraints:** `locations` enforces `UNIQUE (building_id, room_code)` so room numbers can repeat across different buildings without colliding. `sla_policies` enforces `UNIQUE (category_id, severity)`.
3. **Partial unique index for active assignments:** `uq_active_assignment_per_report` guarantees at most one active assignment per report while preserving full historical assignment records.
4. **Immutable audit history:** `report_status_history` stores every transition `(previous_status, new_status, changed_by, remarks, changed_at)` instead of overwriting status notes on `reports`.
5. **Non-destructive duplicate tracking:** `duplicate_links` records candidate matches as an admin-reviewed relationship (`CHECK (report_id <> matched_report_id)`, `UNIQUE (report_id, matched_report_id)`), ensuring user reports are never silently discarded.
