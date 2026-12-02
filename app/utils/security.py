"""Security middleware, input sanitization, password policy, and upload validation."""

import html
import re
import uuid
from typing import Iterable

from flask import Flask, g, request

PASSWORD_POLICY_REGEX = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,128}$"
)


def sanitize_text(value: str | None) -> str | None:
    """Trim whitespace and strip control characters from user input."""
    if value is None:
        return None
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value).strip()
    return cleaned


def escape_output(value: str | None) -> str:
    """HTML-escape untrusted string content."""
    return html.escape(value or "", quote=True)


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate password complexity requirements."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not PASSWORD_POLICY_REGEX.match(password):
        return (
            False,
            "Password must include uppercase, lowercase, a digit, and a special character.",
        )
    return True, ""


def validate_uploaded_file(
    filename: str | None,
    allowed_extensions: Iterable[str] = ("csv",),
) -> tuple[bool, str]:
    """Validate uploaded filename and extension safely."""
    if not filename or "." not in filename:
        return False, "Missing or invalid filename."
    ext = filename.rsplit(".", 1)[1].lower()
    allowed = {e.lower() for e in allowed_extensions}
    if ext not in allowed:
        return False, f"Unsupported file type '.{ext}'. Allowed: {', '.join(sorted(allowed))}."
    return True, ""


def register_security_middleware(app: Flask) -> None:
    """Attach request ID tracking and strict HTTP security headers."""

    @app.before_request
    def attach_request_id():
        g.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )

        # Swagger UI at /api/docs needs inline init; app pages forbid inline scripts.
        if request.path.startswith("/api/docs"):
            csp = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https://cdn.jsdelivr.net; "
                "font-src 'self' https://cdn.jsdelivr.net;"
            )
        else:
            csp = (
                "default-src 'self'; "
                "script-src 'self' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net "
                "https://fonts.googleapis.com; "
                "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; "
                "img-src 'self' data:; "
                "connect-src 'self' ws: wss:; "
                "frame-ancestors 'self'; "
                "base-uri 'self'; "
                "form-action 'self';"
            )
        response.headers.setdefault("Content-Security-Policy", csp)

        if request.is_secure or app.config.get("SESSION_COOKIE_SECURE"):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response
