"""Admin-only user management web routes."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from marshmallow import ValidationError

from app.models.user import USER_ROLES, User
from app.schemas.user import UserCreateSchema
from app.services.user_service import UserServiceError, create_user, list_users, update_user
from app.utils.decorators import admin_required

users_bp = Blueprint("users", __name__, url_prefix="/users")


@users_bp.get("")
@login_required
@admin_required
def index():
    """List all users for administration."""
    page = request.args.get("page", 1, type=int)
    role_filter = request.args.get("role") or None
    pagination = list_users(page=page, per_page=20, role=role_filter)
    managers = User.query.filter(User.role.in_(["admin", "manager"])).order_by(User.name).all()
    return render_template(
        "users/index.html",
        users=pagination.items,
        pagination=pagination,
        managers=managers,
        roles=USER_ROLES,
        role_filter=role_filter,
    )


@users_bp.post("/create")
@login_required
@admin_required
def create():
    """Create a new user from Admin Users UI."""
    schema = UserCreateSchema()
    raw_manager = request.form.get("manager_id")
    try:
        payload = schema.load(
            {
                "name": request.form.get("name", ""),
                "email": request.form.get("email", ""),
                "password": request.form.get("password", ""),
                "role": request.form.get("role", "executive"),
                "manager_id": int(raw_manager) if raw_manager else None,
                "is_active": request.form.get("is_active", "on") == "on",
            }
        )
        create_user(payload)
        flash("User created successfully.", "success")
    except ValidationError as err:
        for msgs in err.messages.values():
            for msg in msgs:
                flash(msg, "danger")
    except UserServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("users.index"))


@users_bp.post("/<int:user_id>/toggle")
@login_required
@admin_required
def toggle_active(user_id: int):
    """Activate, deactivate, or unlock a user account."""
    user = User.query.get_or_404(user_id)
    action = request.form.get("action", "toggle")
    try:
        if action == "unlock":
            update_user(user_id, {"unlock": True})
            flash(f"Unlocked {user.email}.", "success")
        else:
            update_user(user_id, {"is_active": not user.is_active})
            flash(f"Updated status for {user.email}.", "success")
    except UserServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("users.index"))
