"""REST API v1 user administration endpoints (Admin-only)."""

from flask import request
from flask_login import login_required
from flask_smorest import Blueprint

from app.schemas.user import UserCreateSchema, UserUpdateSchema
from app.services.user_service import UserServiceError, create_user, list_users, update_user
from app.utils.decorators import admin_required
from app.utils.responses import api_error, api_success, pagination_meta

api_users_blp = Blueprint(
    "api_users",
    __name__,
    url_prefix="/api/v1/users",
    description="Admin user management endpoints",
)


@api_users_blp.route("", methods=["GET"])
@login_required
@admin_required
def api_list_users():
    """List users with pagination."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 20, type=int)))
    role = request.args.get("role") or None

    pagination = list_users(page=page, per_page=per_page, role=role)
    return api_success(
        data=[u.to_dict() for u in pagination.items],
        meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
    )


@api_users_blp.route("", methods=["POST"])
@login_required
@admin_required
@api_users_blp.arguments(UserCreateSchema)
def api_create_user(payload):
    """Create a new user (Admin-only)."""
    try:
        user = create_user(payload)
        return api_success(data=user.to_dict(), status_code=201)
    except UserServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_users_blp.route("/<int:user_id>", methods=["PATCH"])
@login_required
@admin_required
@api_users_blp.arguments(UserUpdateSchema)
def api_update_user(payload, user_id: int):
    """Update user properties, role, or unlock account."""
    try:
        user = update_user(user_id, payload)
        return api_success(data=user.to_dict())
    except UserServiceError as err:
        return api_error(err.message, status_code=err.status_code)
