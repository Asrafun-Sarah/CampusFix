"""Authenticated reporting routes: create, detail, my reports, comments, verify, attachments, notifications."""

from io import BytesIO
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_file, url_for

from app.repositories import catalog_repo, notifications_repo, reports_repo, workflow_repo
from app.security import login_required
from app.uploads import UploadError, save_image_upload, read_stored_image

bp = Blueprint("reports", __name__)


def _is_assigned_staff(user: dict, report: dict) -> bool:
    if not user or user.get("role_code") != "staff":
        return False

    directly_assigned = report.get("assigned_staff_id") == user.get("id")
    assigned_department = report.get("assigned_department_id")

    department_match = (
        assigned_department is not None
        and assigned_department == user.get("department_id")
    )

    return directly_assigned or department_match


def _has_sensitive_report_access(user: dict, report: dict) -> bool:
    if not user:
        return False
    if user.get("role_code") == "admin":
        return True
    if user.get("id") == report.get("reporter_id"):
        return True
    return _is_assigned_staff(user, report)


def _can_view_report(user: dict, report: dict) -> bool:
    return bool(
        report.get("is_public") or _has_sensitive_report_access(user, report)
    )


@bp.route("/reports/new", methods=["GET", "POST"])
@login_required
def create_report():
    categories = catalog_repo.list_categories()
    buildings = catalog_repo.list_buildings()
    departments = catalog_repo.list_departments()
    locations = catalog_repo.list_locations()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        category_id = request.form.get("category_id", type=int)
        building_id = request.form.get("building_id", type=int)
        department_id = request.form.get("department_id", type=int)
        location_id = request.form.get("location_id", type=int)
        severity = (request.form.get("severity") or "medium").lower()
        is_public = request.form.get("is_public") == "on"

        errors: list[str] = []
        if len(title) < 5:
            errors.append("Issue title must be at least 5 characters.")
        if len(description) < 10:
            errors.append("Please provide a clearer description (at least 10 characters).")
        if not category_id:
            errors.append("Please choose a problem category.")
        if not building_id:
            errors.append("Please choose a building.")
        if not location_id:
            errors.append("Please choose a specific room or location.")
        if severity not in ("low", "medium", "high", "critical"):
            errors.append("Invalid severity level.")

        attachment_meta = None
        if not errors:
            try:
                attachment_meta = save_image_upload(request.files.get("photo"))
            except UploadError as exc:
                errors.append(str(exc))

        if errors:
            for msg in errors:
                flash(msg, "danger")
            return (
                render_template(
                    "reports/create.html",
                    categories=categories,
                    buildings=buildings,
                    departments=departments,
                    locations=locations,
                    form=request.form,
                ),
                400,
            )

        try:
            created = reports_repo.create_report_with_attachment(
                title=title,
                description=description,
                category_id=category_id,
                building_id=building_id,
                department_id=department_id,
                location_id=location_id,
                reporter_id=g.user["id"],
                severity=severity,
                is_public=is_public,
                attachment=attachment_meta,
            )
        except Exception as exc:
            flash(f"Could not submit report: {exc}", "danger")
            return (
                render_template(
                    "reports/create.html",
                    categories=categories,
                    buildings=buildings,
                    departments=departments,
                    locations=locations,
                    form=request.form,
                ),
                400,
            )

        dup_count = created.get("duplicate_candidates_count", 0)
        if dup_count > 0:
            flash(
                f"Report {created['report_code']} submitted! Note: {dup_count} similar recent report(s) were flagged for admin review (your report was kept).",
                "warning",
            )
        else:
            flash(f"Report {created['report_code']} submitted successfully!", "success")

        return redirect(url_for("reports.detail", report_code=created["report_code"]))

    return render_template(
        "reports/create.html",
        categories=categories,
        buildings=buildings,
        departments=departments,
        locations=locations,
        form={"is_public": "on", "severity": "medium"},
    )


@bp.route("/reports/mine")
@login_required
def my_reports():
    status = request.args.get("status", "").strip()
    reports = reports_repo.list_reports(
        reporter_id=g.user["id"],
        status=status or None,
        limit=100,
    )
    return render_template("reports/list.html", reports=reports, status_filter=status)


@bp.route("/reports/<report_code>")
@login_required
def detail(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)
    if not _can_view_report(g.user, report):
        abort(403)

    show_sensitive_details = _has_sensitive_report_access(g.user, report)

    show_internal = (
        g.user.get("role_code") == "admin"
        or _is_assigned_staff(g.user, report)
    )

    if show_sensitive_details:
        history = reports_repo.get_report_history(report["id"])
        verifications = reports_repo.get_report_verifications(report["id"])
    else:
        history = reports_repo.get_public_report_history(report["id"])
        verifications = []

    comments = reports_repo.get_report_comments(
        report["id"], include_internal=show_internal
    )
    attachments = reports_repo.get_report_attachments(report["id"])
    tasks = reports_repo.get_report_tasks(report["id"]) if show_internal else []

    can_verify = (
        report["status"] == "resolved"
        and (g.user["id"] == report["reporter_id"] or g.user["role_code"] == "admin")
    )
    can_cancel = (
        report["status"] in ("submitted", "under_review")
        and (g.user["id"] == report["reporter_id"] or g.user["role_code"] == "admin")
    )
    allowed_next = workflow_repo.ALLOWED_NEXT_STATUSES.get(report["status"], ())
    staff_users = []
    departments = []
    if g.user["role_code"] == "admin":
        from app.repositories import users_repo
        staff_users = users_repo.list_staff_users()
        departments = catalog_repo.list_departments()

    return render_template(
        "reports/detail.html",
        report=report,
        history=history,
        comments=comments,
        attachments=attachments,
        verifications=verifications,
        tasks=tasks,
        show_internal=show_internal,
        show_sensitive_details=show_sensitive_details,
        can_verify=can_verify,
        can_cancel=can_cancel,
        allowed_next=allowed_next,
        staff_users=staff_users,
        departments=departments,
    )


@bp.route("/reports/<report_code>/comments", methods=["POST"])
@login_required
def post_comment(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)
    if not _can_view_report(g.user, report):
        abort(403)

    body = (request.form.get("body") or "").strip()
    is_internal = bool(
        request.form.get("is_internal") == "on"
        and (
            g.user.get("role_code") == "admin"
            or _is_assigned_staff(g.user, report)
        )
    )

    if len(body) < 2:
        flash("Comment cannot be empty.", "danger")
        return redirect(url_for("reports.detail", report_code=report_code))

    workflow_repo.add_comment(report["id"], g.user["id"], body, is_internal=is_internal)
    flash("Note added." if is_internal else "Comment posted.", "success")
    return redirect(url_for("reports.detail", report_code=report_code))


@bp.route("/reports/<report_code>/verify", methods=["POST"])
@login_required
def verify_resolution(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)
    if g.user["id"] != report["reporter_id"] and g.user["role_code"] != "admin":
        abort(403)
    if report["status"] != "resolved":
        flash("Only resolved reports can be verified or reopened here.", "warning")
        return redirect(url_for("reports.detail", report_code=report_code))

    decision = request.form.get("decision")
    is_confirmed = decision == "confirm"
    rating = request.form.get("rating", type=int)
    if rating is not None and not (1 <= rating <= 5):
        rating = None
    feedback = (request.form.get("feedback") or "").strip()

    try:
        workflow_repo.record_verification(
            report_id=report["id"],
            verified_by=g.user["id"],
            is_confirmed=is_confirmed,
            rating=rating if is_confirmed else None,
            feedback=feedback,
        )
        flash(
            "Thank you! The issue has been marked Verified."
            if is_confirmed
            else "The report has been reopened for further attention.",
            "success" if is_confirmed else "warning",
        )
    except Exception as exc:
        flash(f"Could not update verification: {exc}", "danger")

    return redirect(url_for("reports.detail", report_code=report_code))


@bp.route("/reports/<report_code>/cancel", methods=["POST"])
@login_required
def cancel_report(report_code: str):
    report = reports_repo.get_report_by_code(report_code)
    if not report:
        abort(404)
    if g.user["id"] != report["reporter_id"] and g.user["role_code"] != "admin":
        abort(403)

    remarks = (request.form.get("remarks") or "Cancelled by reporter.").strip()
    try:
        workflow_repo.transition_status(report["id"], "cancelled", g.user["id"], remarks)
        flash("Report cancelled.", "info")
    except Exception as exc:
        flash(f"Cannot cancel this report: {exc}", "danger")

    return redirect(url_for("reports.detail", report_code=report_code))


@bp.route("/attachments/<int:attachment_id>")
@login_required
def serve_attachment(attachment_id: int):
    attachment = reports_repo.get_attachment_by_id(attachment_id)
    if not attachment:
        abort(404)

    report = reports_repo.get_report_by_id(attachment["report_id"])
    if not report or not _can_view_report(g.user, report):
        abort(403)

    try:
        image_data = read_stored_image(attachment["stored_filename"])
    except FileNotFoundError:
        abort(404)

    return send_file(
        image_data,
        mimetype=attachment["mime_type"],
        download_name=attachment["original_filename"],
        max_age=0,
    )


@bp.route("/notifications")
@login_required
def notifications():
    items = notifications_repo.list_for_user(g.user["id"])
    return render_template("reports/notifications.html", notifications=items)


@bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notification_id: int):
    notifications_repo.mark_read(notification_id, g.user["id"])
    return redirect(url_for("reports.notifications"))


@bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    notifications_repo.mark_all_read(g.user["id"])
    flash("All notifications marked as read.", "success")
    return redirect(url_for("reports.notifications"))
