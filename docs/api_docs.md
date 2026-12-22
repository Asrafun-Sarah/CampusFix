# CampusFix REST API Reference (`/api/v1`)

All JSON endpoints live under `/api/v1`. Session authentication applies automatically for protected endpoints.

## `GET /api/v1/stats`
Public maintenance summary statistics pulled from `v_public_dashboard_stats`.

**Auth:** Public

**Response `200 OK`:**
```json
{
  "total_reported": 14,
  "pending_issues": 4,
  "in_progress_issues": 5,
  "resolved_issues": 5,
  "overdue_issues": 3,
  "contains_demo_data": true
}
```

## `GET /api/v1/locations?building_id={id}`
List active locations/rooms, optionally filtered by building ID.

**Auth:** Public

## `GET /api/v1/reports/check-duplicates?location_id={id}&category_id={id}&title={text}`
Returns up to 5 recent similar reports ranked by similarity score (`0–100`) to warn submitters before creating duplicates.

**Auth:** Authenticated users (`401` if signed out)

## `GET /api/v1/reports/search?q={text}&status={st}&category_id={id}&building_id={id}&limit={n}`
Search reports by tracking code, title, building, or room.

**Auth:** Public (returns only `is_public = TRUE` reports for anonymous/student/teacher callers; staff and admins see all reports).
