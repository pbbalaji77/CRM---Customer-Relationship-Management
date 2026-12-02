"""Web authentication and profile routes."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from marshmallow import ValidationError

from app.extensions import limiter
from app.schemas.auth import (
    ChangePasswordSchema,
    ForgotPasswordSchema,
    LoginSchema,
    ResetPasswordSchema,
)
from app.schemas.user import ProfileUpdateSchema
from app.services.auth_service import (
    AuthError,
    authenticate_user,
    change_user_password,
    complete_password_reset,
    logout_current_user,
    request_password_reset,
    verify_password_reset_token,
)
from app.services.user_service import update_profile

auth_bp = Blueprint("auth", __name__)


@auth_bp.get("/")
def index():
    """Redirect root traffic to dashboard or login."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/auth/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    """Render login form and authenticate user session."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        schema = LoginSchema()
        try:
            payload = schema.load(
                {
                    "email": request.form.get("email", ""),
                    "password": request.form.get("password", ""),
                    "remember": request.form.get("remember") == "on",
                }
            )
            authenticate_user(
                email=payload["email"],
                password=payload["password"],
                remember=payload.get("remember", False),
            )
            flash("Signed in successfully.", "success")
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("dashboard.index"))
        except ValidationError as err:
            for msgs in err.messages.values():
                for msg in msgs:
                    flash(msg, "danger")
        except AuthError as err:
            flash(err.message, "danger")
            return render_template("auth/login.html"), err.status_code

    return render_template("auth/login.html")


@auth_bp.post("/auth/logout")
@login_required
def logout():
    """End authenticated user session."""
    logout_current_user(current_user)
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/auth/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def forgot_password():
    """Send password reset link if email exists."""
    if request.method == "POST":
        schema = ForgotPasswordSchema()
        try:
            payload = schema.load({"email": request.form.get("email", "")})
            request_password_reset(payload["email"])
            flash(
                "If an account exists for that email, a password reset link has been sent.",
                "info",
            )
            return redirect(url_for("auth.login"))
        except ValidationError:
            flash("Please enter a valid email address.", "danger")
    return render_template("auth/forgot_password.html")


@auth_bp.route("/auth/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def reset_password(token: str):
    """Verify reset token and update password."""
    try:
        verify_password_reset_token(token)
    except AuthError as err:
        flash(err.message, "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        schema = ResetPasswordSchema()
        try:
            payload = schema.load(
                {
                    "token": token,
                    "new_password": request.form.get("new_password", ""),
                    "confirm_password": request.form.get("confirm_password", ""),
                }
            )
            complete_password_reset(token, payload["new_password"])
            flash("Your password has been reset. You may now sign in.", "success")
            return redirect(url_for("auth.login"))
        except ValidationError as err:
            for msgs in err.messages.values():
                for msg in msgs:
                    flash(msg, "danger")
        except AuthError as err:
            flash(err.message, "danger")

    return render_template("auth/reset_password.html", token=token)


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update authenticated user profile."""
    if request.method == "POST":
        action = request.form.get("action", "profile")
        if action == "password":
            schema = ChangePasswordSchema()
            try:
                payload = schema.load(
                    {
                        "current_password": request.form.get("current_password", ""),
                        "new_password": request.form.get("new_password", ""),
                        "confirm_password": request.form.get("confirm_password", ""),
                    }
                )
                change_user_password(
                    current_user,
                    payload["current_password"],
                    payload["new_password"],
                )
                flash("Password changed successfully.", "success")
            except ValidationError as err:
                for msgs in err.messages.values():
                    for msg in msgs:
                        flash(msg, "danger")
            except AuthError as err:
                flash(err.message, "danger")
        else:
            schema = ProfileUpdateSchema()
            try:
                payload = schema.load({"name": request.form.get("name", "")})
                update_profile(current_user, payload["name"])
                flash("Profile updated.", "success")
            except ValidationError as err:
                for msgs in err.messages.values():
                    for msg in msgs:
                        flash(msg, "danger")

    return render_template("auth/profile.html")
