"""CampusFix Flask application factory."""

from datetime import datetime
from flask import Flask, g, render_template, session

from app.config import get_config
from app.db import init_db_pool, query_one
from app.i18n import get_locale, load_translations, t
from app.security import get_csrf_token, validate_csrf


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))

    if app.config.get("TRUST_PROXY", False):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    init_db_pool(app)
    load_translations()

    @app.before_request
    def load_current_user() -> None:
        g.user = None
        g.unread_notifications = 0
        user_id = session.get("user_id")
        if user_id:
            try:
                user = query_one(
                    """
                    SELECT u.id, u.full_name, u.email, u.university_id,
                           u.department_id, u.preferred_lang, u.is_active,
                           u.verification_status, u.verification_note,
                           r.code AS role_code, r.name AS role_name,
                           d.name AS department_name
                    FROM users u
                    JOIN roles r ON r.id = u.role_id
                    LEFT JOIN departments d ON d.id = u.department_id
                    WHERE u.id = %s AND u.is_active = TRUE
                    """,
                    (user_id,),
                )
                if user:
                    g.user = user
                    count_row = query_one(
                        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = %s AND is_read = FALSE",
                        (user_id,),
                    )
                    g.unread_notifications = int(count_row["cnt"]) if count_row else 0
                else:
                    session.clear()
            except Exception:
                # Database may not be initialized yet (e.g. Phase 1 smoke test)
                g.user = None
                g.unread_notifications = 0

        validate_csrf()

    @app.context_processor
    def inject_globals() -> dict:
        return {
            "t": t,
            "current_lang": get_locale(),
            "csrf_token": get_csrf_token,
            "current_user": g.get("user"),
            "current_app": app,
            "unread_notifications": g.get("unread_notifications", 0),
            "demo_banner_enabled": app.config.get("DEMO_BANNER_ENABLED", True),
            "current_year": datetime.now().year,
        }

    @app.template_filter("status_label")
    def status_label_filter(value: str | None) -> str:
        if not value:
            return "—"
        return t(f"status.{value}")

    @app.template_filter("status_badge")
    def status_badge_filter(value: str | None) -> str:
        mapping = {
            "submitted": "badge-slate",
            "under_review": "badge-indigo",
            "assigned": "badge-blue",
            "in_progress": "badge-amber",
            "resolved": "badge-emerald",
            "verified": "badge-teal",
            "closed": "badge-gray",
            "rejected": "badge-red",
            "cancelled": "badge-gray",
            "reopened": "badge-orange",
        }
        return mapping.get(value or "", "badge-slate")

    @app.template_filter("severity_badge")
    def severity_badge_filter(value: str | None) -> str:
        mapping = {
            "low": "badge-slate",
            "medium": "badge-blue",
            "high": "badge-amber",
            "critical": "badge-red",
            "urgent": "badge-red",
        }
        return mapping.get(value or "", "badge-slate")

    @app.template_filter("dt")
    def format_dt(value) -> str:
        if value is None:
            return "—"
        if isinstance(value, str):
            return value
        return value.strftime("%d %b %Y, %I:%M %p")

    @app.template_filter("date_short")
    def format_date_short(value) -> str:
        if value is None:
            return "—"
        if isinstance(value, str):
            return value
        return value.strftime("%d %b %Y")

    # Register all application blueprints
    from app.routes.public import bp as public_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.reports import bp as reports_bp
    from app.routes.staff import bp as staff_bp
    from app.routes.admin import bp as admin_bp
    from app.routes.api import bp as api_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "script-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';",
        )
        return response

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(429)
    def too_many_requests(err):
        return render_template("errors/429.html", message=getattr(err, "description", "")), 429

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500

    return app
