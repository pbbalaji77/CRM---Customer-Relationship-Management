"""Reusable RBAC and resource ownership authorization helpers."""

from functools import wraps

from flask import abort, request
from flask_login import current_user

from app.models.user import User


def roles_required(*roles: str):
    """Restrict access to authenticated users holding one of the allowed roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                if request.path.startswith("/api"):
                    abort(401, description="Authentication required.")
                return abort(401)
            if not getattr(current_user, "is_active", True):
                abort(403, description="User account is inactive.")
            if current_user.role not in roles:
                abort(
                    403,
                    description=f"Role '{current_user.role}' is not authorized for this action.",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def admin_required(fn):
    """Restrict access to Admin users."""
    return roles_required("admin")(fn)


def can_access_owner_id(user: User, owner_id: int | None) -> bool:
    """Check whether a user can view/modify a resource owned by owner_id."""
    if user.is_admin:
        return True
    if user.is_manager:
        if owner_id is None:
            return True
        return owner_id in set(user.get_team_user_ids())
    return owner_id == user.id


def accessible_owner_ids(user: User) -> list[int] | None:
    """Return list of owner IDs visible to user, or None when unrestricted (admin)."""
    if user.is_admin:
        return None
    return user.get_team_user_ids()
