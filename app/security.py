"""Authentication, password hashing, CSRF protection, and RBAC helpers."""

import hmac
import secrets
from functools import wraps
from typing import Callable
from urllib.parse import urljoin, urlparse

from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(plain_password: str) -> str:
    """Hash a password using Werkzeug's scrypt implementation."""
    return generate_password_hash(plain_password, method="scrypt")


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify a plaintext password against a stored password hash."""
    if not password_hash or not plain_password:
        return False
    return check_password_hash(password_hash, plain_password)


def get_csrf_token() -> str:
    """Return the session CSRF token, generating one if missing."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> None:
    """Validate CSRF token for state-changing HTTP requests."""
    if current_app.config.get("TESTING") and not current_app.config.get("WTF_CSRF_ENABLED", True):
        return
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return

    session_token = session.get("_csrf_token", "")
    submitted_token = (
        request.form.get("csrf_token")
        or request.headers.get("X-CSRF-Token")
        or (request.get_json(silent=True) or {}).get("csrf_token")
        or ""
    )
    if not session_token or not submitted_token or not hmac.compare_digest(session_token, submitted_token):
        abort(400, description="Invalid or missing CSRF token.")


def is_safe_redirect_url(target: str | None) -> bool:
    """Ensure post-login redirects stay on the same origin."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def login_required(view: Callable) -> Callable:
    """Require an authenticated user session for the decorated endpoint."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            if request.path.startswith("/api/"):
                return {"error": "Authentication required."}, 401
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        if (
            user_is_pending_student(g.get("user"))
            and request.endpoint not in {
                "auth.verification_pending",
                "auth.profile",
            }
        ):
            if request.path.startswith("/api/"):
                return {
                    "error": "Student account verification is pending."
                }, 403
            flash(
                "Your student account must be verified by an administrator first.",
                "warning",
            )
            return redirect(url_for("auth.verification_pending"))
        return view(*args, **kwargs)

    return wrapped


def user_is_pending_student(user: dict | None) -> bool:
    return bool(
        user
        and user.get("role_code") == "student"
        and user.get("verification_status") != "verified"
    )


def roles_required(*allowed_roles: str) -> Callable:
    """Require the authenticated user to hold one of the specified role codes."""

    def decorator(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = g.get("user")
            if user is None:
                if request.path.startswith("/api/"):
                    return {"error": "Authentication required."}, 401
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            if user.get("role_code") not in allowed_roles:
                if request.path.startswith("/api/"):
                    return {"error": "Forbidden: insufficient permissions."}, 403
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def can_view_internal_notes(user: dict | None) -> bool:
    """Return True if the user may view internal staff/admin repair notes."""
    return bool(user and user.get("role_code") in ("staff", "admin"))
