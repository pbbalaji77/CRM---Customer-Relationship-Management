"""Centralized error handlers returning JSON for /api routes and HTML otherwise."""

from flask import Flask, render_template, request
from flask_limiter.errors import RateLimitExceeded
from flask_wtf.csrf import CSRFError
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException

from app.utils.responses import api_error


def _wants_json_response() -> bool:
    """Return True if the request targets /api or explicitly accepts JSON."""
    if request.path.startswith("/api"):
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return (
        best == "application/json"
        and request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]
    )


def _render_error(status_code: int, title: str, message: str, details=None):
    if _wants_json_response():
        return api_error(message=message, status_code=status_code, details=details)

    template_map = {
        403: "errors/403.html",
        404: "errors/404.html",
        500: "errors/500.html",
    }
    template = template_map.get(status_code, "errors/error.html")
    return (
        render_template(
            template,
            status_code=status_code,
            title=title,
            message=message,
        ),
        status_code,
    )


def register_error_handlers(app: Flask) -> None:
    """Attach HTTP and validation error handlers to the Flask application."""

    @app.errorhandler(ValidationError)
    def handle_marshmallow_validation(err: ValidationError):
        return api_error(
            message="Validation failed",
            status_code=422,
            details=err.messages,
            code="VALIDATION_ERROR",
        )

    @app.errorhandler(CSRFError)
    def handle_csrf_error(err: CSRFError):
        return _render_error(400, "Bad Request", f"CSRF validation failed: {err.description}")

    @app.errorhandler(400)
    def handle_400(err):
        desc = getattr(err, "description", "Bad request.")
        return _render_error(400, "Bad Request", desc)

    @app.errorhandler(401)
    def handle_401(err):
        desc = getattr(err, "description", "Authentication required.")
        return _render_error(401, "Unauthorized", desc)

    @app.errorhandler(403)
    def handle_403(err):
        desc = getattr(err, "description", "You do not have permission to access this resource.")
        return _render_error(403, "Forbidden", desc)

    @app.errorhandler(404)
    def handle_404(err):
        desc = getattr(err, "description", "The requested resource was not found.")
        return _render_error(404, "Page Not Found", desc)

    @app.errorhandler(409)
    def handle_409(err):
        desc = getattr(err, "description", "Resource conflict.")
        return _render_error(409, "Conflict", desc)

    @app.errorhandler(422)
    def handle_422(err):
        desc = getattr(err, "description", "Unprocessable entity.")
        details = getattr(err, "data", {}).get("messages") if hasattr(err, "data") else None
        return _render_error(422, "Unprocessable Entity", desc, details=details)

    @app.errorhandler(RateLimitExceeded)
    @app.errorhandler(429)
    def handle_429(err):
        desc = getattr(err, "description", "Too many requests. Please slow down.")
        return _render_error(429, "Too Many Requests", desc)

    @app.errorhandler(500)
    def handle_500(err):
        app.logger.exception("Internal server error: %s", err)
        return _render_error(500, "Internal Server Error", "An unexpected error occurred.")

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = err.code or 500
        return _render_error(code, err.name, err.description or "Request error.")
