"""Flask application factory."""

import os
import sys

from flask import Flask, jsonify, redirect, request, url_for
from sqlalchemy import text

from app.extensions import (
    api,
    csrf,
    db,
    limiter,
    login_manager,
    mail,
    migrate,
    socketio,
)
from app.utils.errors import register_error_handlers
from app.utils.logging import configure_logging
from app.utils.responses import api_error
from app.utils.security import register_security_middleware
from config import config_by_name


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    config_cls = config_by_name.get(config_name, config_by_name["default"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)

    if config_name == "production":
        secret = app.config.get("SECRET_KEY", "")
        if not secret or secret.startswith("dev-insecure"):
            raise RuntimeError(
                "SECRET_KEY environment variable must be set to a strong secret in production."
            )

    db_uri = app.config["SQLALCHEMY_DATABASE_URI"]
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = config_cls.get_engine_options(db_uri)

    # Ensure runtime directories exist
    os.makedirs(app.instance_path, exist_ok=True)
    log_dir = app.config.get("LOG_DIR", "logs")
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    # Initialize core extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    mail.init_app(app)
    api.init_app(app)

    async_mode = app.config.get("SOCKETIO_ASYNC_MODE")
    if not async_mode:
        try:
            import eventlet  # noqa: F401

            async_mode = "eventlet"
        except ImportError:
            async_mode = "threading"

    socketio_kwargs: dict = {
        "cors_allowed_origins": os.environ.get("CORS_ALLOWED_ORIGINS", "*"),
        "async_mode": async_mode,
    }
    if app.config.get("SOCKETIO_MESSAGE_QUEUE"):
        socketio_kwargs["message_queue"] = app.config["SOCKETIO_MESSAGE_QUEUE"]

    socketio.init_app(app, **socketio_kwargs)

    # Import models so Alembic/SQLAlchemy registers all metadata
    from app import models  # noqa: F401
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        if request.path.startswith("/api"):
            return api_error("Authentication required.", status_code=401)
        return redirect(url_for("auth.login", next=request.path))

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    # Security headers, request ID, logging, and error handlers
    configure_logging(app)
    register_security_middleware(app)
    register_error_handlers(app)

    # Template helper for conditional navigation links
    @app.context_processor
    def inject_helpers():
        def has_endpoint(endpoint_name: str) -> bool:
            return endpoint_name in app.view_functions

        return {"has_endpoint": has_endpoint}

    # Register Phase 2-6 blueprints
    from app.routes.activities import activities_bp
    from app.routes.api_activities_tasks import api_activities_blp, api_tasks_blp
    from app.routes.api_auth import api_auth_blp
    from app.routes.api_customers import api_customers_blp
    from app.routes.api_deals import api_deals_blp
    from app.routes.api_dsa import api_dsa_blp, autocomplete_alias_bp
    from app.routes.api_leads import api_leads_blp
    from app.routes.api_users import api_users_blp
    from app.routes.audit import api_audit_blp, audit_bp
    from app.routes.auth import auth_bp
    from app.routes.customers import customers_bp
    from app.routes.dashboard import api_dashboard_blp, dashboard_bp
    from app.routes.deals import deals_bp
    from app.routes.leads import leads_bp
    from app.routes.notifications import api_notifications_blp, notifications_bp
    from app.routes.reports import api_reports_blp, reports_bp
    from app.routes.tasks import tasks_bp
    from app.routes.users import users_bp
    from app.services.dsa_service import DSAContainer
    from app.sockets.events import register_socket_handlers
    from app.tasks.scheduler import init_scheduler

    app.extensions["dsa"] = DSAContainer(cache_capacity=128)

    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(leads_bp)
    app.register_blueprint(deals_bp)
    app.register_blueprint(activities_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(autocomplete_alias_bp)

    api.register_blueprint(api_auth_blp)
    api.register_blueprint(api_users_blp)
    api.register_blueprint(api_customers_blp)
    api.register_blueprint(api_leads_blp)
    api.register_blueprint(api_deals_blp)
    api.register_blueprint(api_activities_blp)
    api.register_blueprint(api_tasks_blp)
    api.register_blueprint(api_dsa_blp)
    api.register_blueprint(api_dashboard_blp)
    api.register_blueprint(api_notifications_blp)
    api.register_blueprint(api_reports_blp)
    api.register_blueprint(api_audit_blp)

    register_socket_handlers()

    # Register CLI commands
    from seed import register_cli_commands

    register_cli_commands(app)

    # Health & readiness endpoints (checks DB and Redis)
    @app.get("/health")
    def health_check():
        checks: dict[str, str] = {}
        healthy = True

        try:
            db.session.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception as exc:
            app.logger.error("Health check DB error: %s", exc)
            checks["database"] = "error"
            healthy = False

        redis_url = app.config.get("REDIS_URL")
        if redis_url:
            try:
                import redis

                client = redis.from_url(redis_url, socket_connect_timeout=2)
                client.ping()
                checks["redis"] = "ok"
            except Exception as exc:
                app.logger.error("Health check Redis error: %s", exc)
                checks["redis"] = "error"
                healthy = False
        else:
            checks["redis"] = "not_configured"

        status_code = 200 if healthy else 503
        return (
            jsonify(
                {
                    "status": "ok" if healthy else "degraded",
                    "service": "crm-pro",
                    "checks": checks,
                }
            ),
            status_code,
        )

    @app.get("/ready")
    def readiness_check():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ready"}), 200
        except Exception as exc:
            app.logger.error("Readiness check failed: %s", exc)
            return jsonify({"status": "not_ready"}), 503

    _is_cli_db = len(sys.argv) > 1 and sys.argv[1] in {"db", "seed", "routes"}
    if not _is_cli_db and not app.config.get("TESTING", False):
        init_scheduler(app)

    return app
