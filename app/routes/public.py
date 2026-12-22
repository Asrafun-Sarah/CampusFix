"""Public routes: homepage, public issues browser, report tracking, and language toggle."""

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

from app.repositories import catalog_repo, reports_repo
from app.security import is_safe_redirect_url

bp = Blueprint("public", __name__)

FAQS = [
    {
        "q": "Who can report a maintenance issue on CampusFix?",
        "a": "Registered students, teachers, and general campus users can submit maintenance reports, attach photos, and track progress through to resolution.",
    },
    {
        "q": "How do I track a report I submitted?",
        "a": "Every report receives a unique tracking ID (for example, CF-2026-00001). Enter that ID on the Track Report page to see its current status and complete audit timeline.",
    },
    {
        "q": "What happens if two people report the same issue?",
        "a": "CampusFix checks location, category, and title similarity to flag potential duplicates for administrator review. Reports are never automatically deleted.",
    },
    {
        "q": "Are the statistics and departments shown official RUET records?",
        "a": "No. This pilot preview uses clearly labeled demonstration data and configurable placeholder SLA deadlines until verified campus records are loaded.",
    },
    {
        "q": "Can I confirm whether my reported issue was actually fixed?",
        "a": "Yes. Once maintenance staff mark a report as Resolved, the original reporter can confirm the fix (moving it to Verified) or reopen it with feedback.",
    },
]


@bp.route("/")
def index():
    """CampusFix homepage with live PostgreSQL stats and recent public issues."""
    stats = reports_repo.get_public_stats()
    recent_issues = reports_repo.list_reports(public_only=True, limit=6)
    categories = catalog_repo.list_categories()
    return render_template(
        "public/index.html",
        stats=stats,
        recent_issues=recent_issues,
        categories=categories,
        faqs=FAQS,
    )


@bp.route("/issues")
def public_issues():
    """Searchable, filterable list of publicly visible campus maintenance reports."""
    filters = {
        "search": request.args.get("q", "").strip(),
        "status": request.args.get("status", "").strip(),
        "category_id": request.args.get("category_id", type=int),
        "building_id": request.args.get("building_id", type=int),
        "department_id": request.args.get("department_id", type=int),
        "priority_level": request.args.get("priority_level", "").strip(),
        "date_from": request.args.get("date_from", "").strip(),
        "date_to": request.args.get("date_to", "").strip(),
    }
    issues = reports_repo.list_reports(
        public_only=True,
        search=filters["search"] or None,
        status=filters["status"] or None,
        category_id=filters["category_id"],
        building_id=filters["building_id"],
        department_id=filters["department_id"],
        priority_level=filters["priority_level"] or None,
        date_from=filters["date_from"] or None,
        date_to=filters["date_to"] or None,
        limit=60,
    )
    return render_template(
        "public/public_issues.html",
        issues=issues,
        filters=filters,
        categories=catalog_repo.list_categories(),
        buildings=catalog_repo.list_buildings(),
        departments=catalog_repo.list_departments(),
    )


@bp.route("/track")
def track_report():
    """Track a report's public status and lifecycle history using its report code."""
    code = (request.args.get("code") or "").strip().upper()
    report = None
    history = []
    not_found = False

    if code:
        report = reports_repo.get_public_report_by_code(code)
        if report:
            history = reports_repo.get_public_report_history(report["id"])
        else:
            not_found = True

    return render_template(
        "public/track.html",
        code=code,
        report=report,
        history=history,
        not_found=not_found,
    )


@bp.route("/language", methods=["POST"])
def set_language():
    lang = (request.form.get("lang") or "en").lower()
    supported = current_app.config.get("SUPPORTED_LANGUAGES", ("en", "bn"))
    if lang in supported:
        session["lang"] = lang
    next_url = request.form.get("next")
    if is_safe_redirect_url(next_url):
        return redirect(next_url)
    return redirect(url_for("public.index"))
