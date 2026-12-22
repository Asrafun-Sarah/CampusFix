"""Maintenance staff workspace routes."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.repositories import reports_repo, workflow_repo
from app.security import roles_required
from app.uploads import UploadError, save_image_upload

bp = Blueprint("staff", __name__, url_prefix="/staff")


@bp.route("/tasks")
@roles_required("staff", "admin")
def dashboard():
    include_all = g.user["role_code"] == "admin" and request.args.get("scope") == "all"
    tasks = workflow_repo.list_staff_tasks(g.user["id"], include_all=include_all)
    counts = {
        "total": len(tasks),
        "pending": sum(1 for t in tasks if t["task_status"] == "pending"),
        "in_progress": sum(1 for t in tasks if t["task_status"] == "in_progress"),
        "completed": sum(1 for t in tasks if t["task_status"] == "completed"),
    }
    return render_template("staff/dashboard.html", tasks=tasks, counts=counts, include_all=include_all)


@bp.route("/tasks/<int:task_id>", methods=["GET", "POST"])
@roles_required("staff", "admin")
def task_detail(task_id: int):
    task = workflow_repo.get_task_by_id(task_id)
    if not task:
        abort(404)
    if g.user["role_code"] != "admin" and task["assigned_staff_id"] != g.user["id"]:
        abort(403)

    if request.method == "POST":
        task_status = (request.form.get("task_status") or "pending").lower()
        work_notes = (request.form.get("work_notes") or "").strip()
        materials_used = (request.form.get("materials_used") or "").strip()

        if task_status not in ("pending", "in_progress", "blocked", "completed"):
            flash("Invalid task status.", "danger")
            return redirect(url_for("staff.task_detail", task_id=task_id))

        try:
            photo = save_image_upload(request.files.get("resolution_photo"))
            if photo:
                workflow_repo.add_resolution_attachment(task["report_id"], g.user["id"], photo)
        except UploadError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("staff.task_detail", task_id=task_id))

        try:
            workflow_repo.update_staff_task(
                task_id=task_id,
                staff_user_id=g.user["id"],
                is_admin=g.user["role_code"] == "admin",
                task_status=task_status,
                work_notes=work_notes,
                materials_used=materials_used,
                sync_report_status=True,
            )
            flash("Task progress updated and synced to report lifecycle.", "success")
        except Exception as exc:
            flash(f"Could not update task: {exc}", "danger")

        return redirect(url_for("staff.task_detail", task_id=task_id))

    attachments = reports_repo.get_report_attachments(task["report_id"])
    history = reports_repo.get_report_history(task["report_id"])
    return render_template("staff/task_detail.html", task=task, attachments=attachments, history=history)
