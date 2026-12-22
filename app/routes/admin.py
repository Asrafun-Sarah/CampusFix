"""Administrator console routes: triage, assignment, duplicates, escalations, master data, users, analytics."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from psycopg import errors as pg_errors

from app.repositories import analytics_repo, catalog_repo, reports_repo, users_repo, workflow_repo
from app.security import hash_password, roles_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@roles_required("admin")
def dashboard():
    overview = analytics_repo.get_admin_overview()
    recent = reports_repo.list_reports(limit=10)
    overdue = reports_repo.list_overdue_reports()[:5]
    recurring = reports_repo.list_recurring_issues()[:5]
    return render_template(
        "admin/dashboard.html",
        overview=overview,
        recent=recent,
        overdue=overdue,
        recurring=recurring,
    )


@bp.route("/reports")
@roles_required("admin")
def reports_queue():
    filters = {
        "search": request.args.get("q", "").strip(),
        "status": request.args.get("status", "").strip(),
        "category_id": request.args.get("category_id", type=int),
        "building_id": request.args.get("building_id", type=int),
        "department_id": request.args.get("department_id", type=int),
        "priority_level": request.args.get("priority_level", "").strip(),
        "date_from": request.args.get("date_from", "").strip(),
        "date_to": request.args.get("date_to", "").strip(),
        "overdue_only": request.args.get("overdue") == "1",
    }
    reports = reports_repo.list_reports(
        search=filters["search"] or None,
        status=filters["status"] or None,
        category_id=filters["category_id"],
        building_id=filters["building_id"],
        department_id=filters["department_id"],
        priority_level=filters["priority_level"] or None,
        date_from=filters["date_from"] or None,
        date_to=filters["date_to"] or None,
        overdue_only=filters["overdue_only"],
        limit=100,
    )
    return render_template(
        "admin/reports.html",
        reports=reports,
        filters=filters,
        categories=catalog_repo.list_categories(),
        buildings=catalog_repo.list_buildings(),
        departments=catalog_repo.list_departments(),
    )


@bp.route("/reports/<report_code>/assign", methods=["POST"])
@roles_required("admin")
def assign_report(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)

    staff_id = request.form.get("assigned_to_user_id", type=int)
    dept_id = request.form.get("assigned_department_id", type=int)
    notes = (request.form.get("notes") or "").strip()
    due_at = (request.form.get("due_at") or "").strip() or None

    if not staff_id and not dept_id:
        flash("Please select a maintenance staff member or department.", "danger")
        return redirect(url_for("reports.detail", report_code=report_code))

    try:
        workflow_repo.assign_report(
            report_id=report["id"],
            assigned_to_user_id=staff_id,
            assigned_department_id=dept_id,
            assigned_by=g.user["id"],
            due_at=due_at,
            notes=notes,
        )
        flash(f"Report {report_code} assigned successfully.", "success")
    except Exception as exc:
        flash(f"Could not assign report: {exc}", "danger")

    return redirect(url_for("reports.detail", report_code=report_code))


@bp.route("/reports/<report_code>/status", methods=["POST"])
@roles_required("admin")
def transition_report(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)

    new_status = (request.form.get("new_status") or "").strip()
    remarks = (request.form.get("remarks") or "").strip()
    try:
        workflow_repo.transition_status(report["id"], new_status, g.user["id"], remarks)
        flash(f"Report {report_code} moved to {new_status.replace('_', ' ').title()}.", "success")
    except Exception as exc:
        flash(f"Invalid transition: {exc}", "danger")

    return redirect(url_for("reports.detail", report_code=report_code))


@bp.route("/reports/<report_code>/priority", methods=["POST"])
@roles_required("admin")
def update_priority(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)

    level = (request.form.get("priority_level") or "medium").lower()
    score = request.form.get("priority_score", default=50, type=int)
    if level not in ("low", "medium", "high", "urgent"):
        flash("Invalid priority level.", "danger")
        return redirect(url_for("reports.detail", report_code=report_code))

    reports_repo.update_priority(report["id"], level, score)
    flash(f"Priority updated to {level.title()} ({score}).", "success")
    return redirect(url_for("reports.detail", report_code=report_code))


@bp.route("/duplicates")
@roles_required("admin")
def duplicates():
    status_filter = request.args.get("status", "").strip()
    links = reports_repo.list_duplicate_links(review_status=status_filter or None)
    return render_template("admin/duplicates.html", links=links, status_filter=status_filter)


@bp.route("/duplicates/<int:link_id>/review", methods=["POST"])
@roles_required("admin")
def review_duplicate(link_id: int):
    decision = (request.form.get("review_status") or "").strip()
    notes = (request.form.get("notes") or "").strip()
    if decision not in ("confirmed_duplicate", "not_duplicate"):
        flash("Invalid review decision.", "danger")
        return redirect(url_for("admin.duplicates"))

    workflow_repo.review_duplicate_link(link_id, decision, g.user["id"], notes)
    flash("Duplicate review saved.", "success")
    return redirect(url_for("admin.duplicates"))


@bp.route("/escalations")
@roles_required("admin")
def escalations():
    overdue = reports_repo.list_overdue_reports()
    recurring = reports_repo.list_recurring_issues()
    return render_template("admin/escalations.html", overdue=overdue, recurring=recurring)


@bp.route("/escalations/run-sweep", methods=["POST"])
@roles_required("admin")
def run_escalation_sweep():
    flagged = workflow_repo.run_escalation_sweep()
    flash(f"Escalation sweep finished: {flagged} newly overdue report(s) escalated.", "success" if flagged == 0 else "warning")
    return redirect(url_for("admin.escalations"))


@bp.route("/master-data")
@roles_required("admin")
def master_data():
    return render_template(
        "admin/master_data.html",
        departments=catalog_repo.list_departments(active_only=False),
        buildings=catalog_repo.list_buildings(active_only=False),
        locations=catalog_repo.list_locations(active_only=False),
        categories=catalog_repo.list_categories(active_only=False),
        slas=catalog_repo.list_sla_policies(),
    )


@bp.route("/master-data/departments", methods=["POST"])
@roles_required("admin")
def add_department():
    code = (request.form.get("code") or "").strip()
    name = (request.form.get("name") or "").strip()
    is_pilot = request.form.get("is_pilot") == "on"
    if not code or not name:
        flash("Department code and name are required.", "danger")
    else:
        try:
            catalog_repo.create_department(code, name, is_pilot)
            flash("Department added.", "success")
        except pg_errors.UniqueViolation:
            flash("Department code already exists.", "danger")
    return redirect(url_for("admin.master_data"))


@bp.route("/master-data/buildings", methods=["POST"])
@roles_required("admin")
def add_building():
    code = (request.form.get("code") or "").strip()
    name = (request.form.get("name") or "").strip()
    zone = (request.form.get("zone") or "Academic Zone").strip()
    floors = max(1, request.form.get("floors", default=1, type=int))
    if not code or not name:
        flash("Building code and name are required.", "danger")
    else:
        try:
            catalog_repo.create_building(code, name, zone, floors)
            flash("Building added.", "success")
        except pg_errors.UniqueViolation:
            flash("Building code already exists.", "danger")
    return redirect(url_for("admin.master_data"))


@bp.route("/master-data/locations", methods=["POST"])
@roles_required("admin")
def add_location():
    building_id = request.form.get("building_id", type=int)
    department_id = request.form.get("department_id", type=int)
    room_code = (request.form.get("room_code") or "").strip()
    label = (request.form.get("label") or "").strip()
    floor_number = request.form.get("floor_number", default=0, type=int)
    location_type = (request.form.get("location_type") or "classroom").strip()
    if not building_id or not room_code or not label:
        flash("Building, room code, and label are required.", "danger")
    else:
        try:
            catalog_repo.create_location(building_id, department_id, room_code, label, floor_number, location_type)
            flash("Location added.", "success")
        except pg_errors.UniqueViolation:
            flash("That room code already exists in the selected building.", "danger")
    return redirect(url_for("admin.master_data"))


@bp.route("/master-data/categories", methods=["POST"])
@roles_required("admin")
def add_category():
    code = (request.form.get("code") or "").strip()
    name_en = (request.form.get("name_en") or "").strip()
    name_bn = (request.form.get("name_bn") or "").strip()
    description = (request.form.get("description") or "").strip()
    default_department_id = request.form.get("default_department_id", type=int)
    if not code or not name_en:
        flash("Category code and English name are required.", "danger")
    else:
        try:
            catalog_repo.create_category(code, name_en, name_bn, description, default_department_id)
            flash("Category added.", "success")
        except pg_errors.UniqueViolation:
            flash("Category code already exists.", "danger")
    return redirect(url_for("admin.master_data"))


@bp.route("/master-data/slas/<int:policy_id>", methods=["POST"])
@roles_required("admin")
def update_sla(policy_id: int):
    response_hours = request.form.get("response_hours", type=int)
    resolution_hours = request.form.get("resolution_hours", type=int)
    if not response_hours or not resolution_hours or resolution_hours < response_hours:
        flash("Resolution hours must be greater than or equal to response hours.", "danger")
    else:
        catalog_repo.update_sla_policy(policy_id, response_hours, resolution_hours)
        flash("SLA policy updated.", "success")
    return redirect(url_for("admin.master_data"))


@bp.route("/users")
@roles_required("admin")
def users():
    return render_template(
        "admin/users.html",
        users=users_repo.list_all_users(),
        roles=users_repo.list_roles(),
        departments=catalog_repo.list_departments(active_only=False),
    )


@bp.route("/users/<int:user_id>/update", methods=["POST"])
@roles_required("admin")
def update_user(user_id: int):
    role_id = request.form.get("role_id", type=int)
    department_id = request.form.get("department_id", type=int)
    is_active = request.form.get("is_active") == "on"
    if not role_id:
        flash("Role is required.", "danger")
        return redirect(url_for("admin.users"))
    if user_id == g.user["id"] and not is_active:
        flash("You cannot deactivate your own administrator account.", "danger")
        return redirect(url_for("admin.users"))

    users_repo.admin_update_user(user_id, role_id, department_id, is_active)
    flash("User permissions updated.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/create", methods=["POST"])
@roles_required("admin")
def create_user():
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    role_code = (request.form.get("role_code") or "staff").strip()
    department_id = request.form.get("department_id", type=int)
    password = request.form.get("password") or ""

    if len(full_name) < 2 or "@" not in email or len(password) < 8:
        flash("Provide a valid name, email, and password (8+ chars).", "danger")
        return redirect(url_for("admin.users"))
    if role_code not in ("student", "teacher", "staff", "admin"):
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.users"))

    try:
        users_repo.create_user(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role_code=role_code,
            department_id=department_id,
        )
        flash(f"User {email} created as {role_code}.", "success")
    except pg_errors.UniqueViolation:
        flash("Email already exists.", "danger")
    return redirect(url_for("admin.users"))


@bp.route("/analytics")
@roles_required("admin")
def analytics():
    return render_template(
        "admin/analytics.html",
        overview=analytics_repo.get_admin_overview(),
        by_category=analytics_repo.get_by_category(),
        by_building=analytics_repo.get_by_building_ranked(),
        by_status=analytics_repo.get_by_status(),
        staff_board=analytics_repo.get_staff_leaderboard(),
        monthly=analytics_repo.get_monthly_trend(),
        slow_resolutions=analytics_repo.get_slow_resolutions(),
        recurring=reports_repo.list_recurring_issues(),
    )



@bp.route("/users/<int:user_id>/verification", methods=["POST"])
@roles_required("admin")
def review_student(user_id: int):
    status = (request.form.get("verification_status") or "").strip()
    note = (request.form.get("verification_note") or "").strip()

    if status not in ("verified", "rejected"):
        flash("Invalid student verification action.", "danger")
        return redirect(url_for("admin.users"))

    if len(note) > 500:
        flash("The review note must be 500 characters or fewer.", "danger")
        return redirect(url_for("admin.users"))

    reviewed = users_repo.review_student_verification(
        user_id=user_id,
        admin_id=g.user["id"],
        status=status,
        note=note,
    )
    if not reviewed:
        flash(
            "That account is not a pending student account, or it has already been reviewed.",
            "warning",
        )
    elif status == "verified":
        flash(f"Student account {reviewed['email']} approved.", "success")
    else:
        flash(f"Student account {reviewed['email']} rejected.", "info")

    return redirect(url_for("admin.users"))
