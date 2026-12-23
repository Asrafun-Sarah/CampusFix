"""Authentication routes: registration, login, logout, and user profile."""

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from psycopg import errors as pg_errors

from app.repositories import catalog_repo, users_repo
from app.security import hash_password, is_safe_redirect_url, login_required, verify_password

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("user"):
        return redirect(url_for("public.index"))

    departments = catalog_repo.list_departments(academic_only=True)
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        university_id = (request.form.get("university_id") or "").strip()
        department_id = request.form.get("department_id", type=int)
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        errors: list[str] = []
        if len(full_name) < 2:
            errors.append("Please enter your full name.")
        if "@" not in email or "." not in email:
            errors.append("Please enter a valid email address.")
        if not university_id:
            errors.append("Your RUET student ID is required.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        if errors:
            for msg in errors:
                flash(msg, "danger")
            return render_template("auth/register.html", departments=departments, form=request.form), 400

        try:
            user = users_repo.create_user(
                full_name=full_name,
                email=email,
                password_hash=hash_password(password),
                role_code="student",
                university_id=university_id,
                verification_status="pending",
                department_id=department_id,
                phone=phone or None,
                preferred_lang=session.get("lang", "en"),
            )
            session.clear()
            session["user_id"] = user["id"]
            session["lang"] = user["preferred_lang"]
            flash(
                "Registration received. An administrator must verify your RUET student identity before you can use CampusFix.",
                "success",
            )
            return redirect(url_for("auth.verification_pending"))
        except pg_errors.UniqueViolation:
            flash("An account with that email or university ID already exists.", "danger")
            return render_template("auth/register.html", departments=departments, form=request.form), 409

    return render_template("auth/register.html", departments=departments, form={})


@bp.route("/verification-pending")
@login_required
def verification_pending():
    if g.user.get("role_code") != "student":
        return redirect(url_for("public.index"))
    if g.user.get("verification_status") == "verified":
        return redirect(url_for("reports.my_reports"))
    return render_template(
        "auth/verification_pending.html",
        verification_status=g.user.get("verification_status"),
        verification_note=g.user.get("verification_note"),
    )


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("public.index"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        next_url = request.form.get("next") or request.args.get("next")

        user = users_repo.find_by_email(email)
        if not user or not user["is_active"] or not verify_password(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email, next_url=next_url), 401

        session.clear()
        session["user_id"] = user["id"]
        session["lang"] = user["preferred_lang"]
        flash(f"Welcome back, {user['full_name']}.", "success")

        if (
            user["role_code"] == "student"
            and user.get("verification_status") != "verified"
        ):
            return redirect(url_for("auth.verification_pending"))

        if is_safe_redirect_url(next_url):
            return redirect(next_url)
        if user["role_code"] == "admin":
            return redirect(url_for("admin.dashboard"))
        if user["role_code"] == "staff":
            return redirect(url_for("staff.dashboard"))
        return redirect(url_for("reports.my_reports"))

    return render_template("auth/login.html", email="", next_url=request.args.get("next", ""))


@bp.route("/logout", methods=["POST"])
def logout():
    lang = session.get("lang", "en")
    session.clear()
    session["lang"] = lang
    flash("You have been signed out.", "info")
    return redirect(url_for("public.index"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    departments = catalog_repo.list_departments(academic_only=True)
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        department_id = request.form.get("department_id", type=int)
        phone = (request.form.get("phone") or "").strip()
        preferred_lang = (request.form.get("preferred_lang") or "en").lower()

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return render_template("auth/profile.html", departments=departments), 400

        users_repo.update_profile(g.user["id"], full_name, department_id, phone, preferred_lang)
        session["lang"] = preferred_lang if preferred_lang in ("en", "bn") else "en"
        flash("Profile updated.", "success")
        return redirect(url_for("auth.profile"))

    user = users_repo.find_by_id(g.user["id"])
    return render_template("auth/profile.html", departments=departments, profile_user=user)
