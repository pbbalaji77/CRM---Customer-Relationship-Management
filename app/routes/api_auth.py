"""REST API v1 authentication endpoints with OpenAPI documentation."""

from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.extensions import limiter
from app.schemas.auth import (
    ChangePasswordSchema,
    ForgotPasswordSchema,
    LoginSchema,
    ResetPasswordSchema,
)
from app.services.auth_service import (
    AuthError,
    authenticate_user,
    change_user_password,
    complete_password_reset,
    logout_current_user,
    request_password_reset,
)
from app.utils.responses import api_error, api_success

api_auth_blp = Blueprint(
    "api_auth",
    __name__,
    url_prefix="/api/v1/auth",
    description="Authentication and password management endpoints",
)


@api_auth_blp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
@api_auth_blp.arguments(LoginSchema)
def api_login(payload):
    """Authenticate a user and establish a session cookie."""
    try:
        user = authenticate_user(
            email=payload["email"],
            password=payload["password"],
            remember=payload.get("remember", False),
        )
        return api_success(data={"user": user.to_dict()})
    except AuthError as err:
        return api_error(err.message, status_code=err.status_code)


@api_auth_blp.route("/logout", methods=["POST"])
@login_required
def api_logout():
    """Log out the currently authenticated user."""
    logout_current_user(current_user)
    return api_success(data={"message": "Logged out successfully."})


@api_auth_blp.route("/me", methods=["GET"])
@login_required
def api_me():
    """Return the authenticated user's profile."""
    return api_success(data={"user": current_user.to_dict()})


@api_auth_blp.route("/change-password", methods=["POST"])
@login_required
@api_auth_blp.arguments(ChangePasswordSchema)
def api_change_password(payload):
    """Change the authenticated user's password."""
    try:
        change_user_password(
            current_user,
            payload["current_password"],
            payload["new_password"],
        )
        return api_success(data={"message": "Password updated successfully."})
    except AuthError as err:
        return api_error(err.message, status_code=err.status_code)


@api_auth_blp.route("/forgot-password", methods=["POST"])
@limiter.limit("5 per minute")
@api_auth_blp.arguments(ForgotPasswordSchema)
def api_forgot_password(payload):
    """Send a password reset token to the user's email."""
    request_password_reset(payload["email"])
    return api_success(
        data={
            "message": "If an account exists for that email, reset instructions have been sent."
        }
    )


@api_auth_blp.route("/reset-password", methods=["POST"])
@limiter.limit("5 per minute")
@api_auth_blp.arguments(ResetPasswordSchema)
def api_reset_password(payload):
    """Reset password using a valid signed reset token."""
    try:
        user = complete_password_reset(payload["token"], payload["new_password"])
        return api_success(data={"user": user.to_dict()})
    except AuthError as err:
        return api_error(err.message, status_code=err.status_code)
