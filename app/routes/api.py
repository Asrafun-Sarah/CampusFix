"""JSON API v1 blueprint for progressive UI enhancements and programmatic access."""

from flask import Blueprint, g, jsonify, request

from app.repositories import catalog_repo, reports_repo
from app.security import login_required

bp = Blueprint("api", __name__, url_prefix="/api/v1")


@bp.route("/stats")
def stats():
    """Public maintenance summary statistics."""
    return jsonify(reports_repo.get_public_stats())


@bp.route("/locations")
def locations():
    """List locations optionally filtered by building_id."""
    building_id = request.args.get("building_id", type=int)
    rows = catalog_repo.list_locations(building_id=building_id)
    return jsonify({"locations": rows})


@bp.route("/reports/check-duplicates")
@login_required
def check_duplicates():
    """Return candidate duplicate reports for the reporting form hint box."""
    location_id = request.args.get("location_id", type=int)
    category_id = request.args.get("category_id", type=int)
    title = (request.args.get("title") or "").strip()

    if not location_id or not category_id:
        return jsonify({"matches": []})

    rows = reports_repo.find_potential_duplicates(location_id, category_id, title)
    # Convert datetimes/Decimals to JSON-friendly values
    matches = [
        {
            "report_code": r["report_code"],
            "title": r["title"],
            "status": r["status"],
            "similarity_score": float(r["similarity_score"]),
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]
    return jsonify({"matches": matches})


@bp.route("/reports/search")
def search_reports():
    """Search public reports (or all reports for admin/staff)."""
    public_only = not (g.get("user") and g.user.get("role_code") in ("admin", "staff"))
    rows = reports_repo.list_reports(
        public_only=public_only,
        search=request.args.get("q", "").strip() or None,
        status=request.args.get("status", "").strip() or None,
        category_id=request.args.get("category_id", type=int),
        building_id=request.args.get("building_id", type=int),
        limit=request.args.get("limit", default=20, type=int),
    )
    items = [
        {
            "report_code": r["report_code"],
            "title": r["title"],
            "category": r["category_name_en"],
            "building": r["building_name"],
            "room_code": r["room_code"],
            "priority_level": r["priority_level"],
            "status": r["status"],
            "is_escalated": r["is_escalated"],
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]
    return jsonify({"reports": items, "count": len(items)})
