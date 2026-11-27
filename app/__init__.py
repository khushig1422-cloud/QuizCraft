"""QuizCraft application factory.

`create_app()` builds the Flask website: it loads configuration,
connects the extensions, registers blueprints and error pages.

Importing `app` (the package) never builds a website by itself,
which makes testing and running different configurations easy.
"""

import logging
import os
from datetime import datetime

from flask import Flask, render_template, request
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from config import get_config

from .extensions import csrf, db, login_manager, migrate

# Importing the models registers every table on SQLAlchemy's metadata.
from . import models  # noqa: E402,F401

_INSECURE_SECRETS = {
    "",
    "dev-only-insecure-key-change-me",
    "replace-this-with-a-long-random-value",
}


def create_app(config_class=None):
    """Create and return a configured Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class or get_config())
    app.logger.setLevel(logging.DEBUG if app.debug else logging.INFO)

    database_uri = str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).strip()
    secret_key = app.config.get("SECRET_KEY")
    secret_key_is_usable = (
        isinstance(secret_key, str)
        and bool(secret_key.strip())
        and secret_key.strip() not in _INSECURE_SECRETS
    )

    # A deployed site must never fall back to the development secret: that
    # would let anyone who knows the default forge login sessions.
    if app.config.get("IS_PRODUCTION"):
        if not secret_key_is_usable:
            raise RuntimeError(
                "SECRET_KEY must be set to a long random value before running "
                "in production. Generate one with: python -c \"import secrets; "
                "print(secrets.token_hex(32))\""
            )
        if not database_uri or database_uri.startswith("sqlite:"):
            raise RuntimeError(
                "Production must use a PostgreSQL DATABASE_URL. SQLite is "
                "only for local development and would be lost on Render's "
                "ephemeral filesystem."
            )
        if not database_uri.lower().startswith("postgresql+psycopg://"):
            raise RuntimeError(
                "Production DATABASE_URL must be a PostgreSQL URL. The app "
                "normalises postgres:// and postgresql:// URLs automatically."
            )
        # The host terminates HTTPS and forwards the original scheme. ProxyFix
        # lets Flask build correct https:// links and set secure cookies.
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1
        )

    # SQLite needs the instance folder for its database file. PostgreSQL does
    # not, so avoid filesystem writes on hosts with ephemeral/read-only disks.
    if database_uri.startswith("sqlite:"):
        os.makedirs(app.instance_path, exist_ok=True)

    # ------------------------------------------------------------------
    # Extensions
    # ------------------------------------------------------------------
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    # ------------------------------------------------------------------
    # Flask-Login: turn the session's user id back into a User object.
    # ------------------------------------------------------------------
    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(models.User, int(user_id))
        except (TypeError, ValueError):
            return None

    # ------------------------------------------------------------------
    # Blueprints (groups of routes)
    # ------------------------------------------------------------------
    from .admin import bp as admin_bp
    from .auth import bp as auth_bp
    from .public import bp as public_bp
    from .skillforge import bp as skillforge_bp
    from .student import bp as student_bp
    from .teacher import bp as teacher_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(skillforge_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(admin_bp)

    # ------------------------------------------------------------------
    # Terminal commands (create-admin, init-db)
    # ------------------------------------------------------------------
    from .commands import register_commands

    register_commands(app)

    # ------------------------------------------------------------------
    # Template globals available in every page
    # ------------------------------------------------------------------
    @app.context_processor
    def inject_globals():
        return {
            "site_name": app.config["SITE_NAME"],
            "current_year": datetime.now().year,
        }

    # ------------------------------------------------------------------
    # Baseline browser security headers for every response.
    # ------------------------------------------------------------------
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if app.config.get("IS_PRODUCTION") and request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    # ------------------------------------------------------------------
    # Friendly error pages
    # ------------------------------------------------------------------
    @app.errorhandler(400)
    def bad_request(error):
        return render_template("errors/400.html", reason=getattr(error, "description", None)), 400

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return render_template("errors/405.html"), 405

    @app.errorhandler(500)
    def server_error(error):
        # Roll back any half-finished database transaction.
        db.session.rollback()
        return render_template("errors/500.html"), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return render_template("errors/400.html", reason=error.description), 400

    return app
