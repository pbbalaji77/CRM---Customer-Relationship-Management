"""User administration and profile management service."""

from app.extensions import db
from app.models.user import User
from app.services.audit_service import record_audit
from app.utils.security import sanitize_text


class UserServiceError(Exception):
    """Domain error raised during user operations."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def list_users(page: int = 1, per_page: int = 20, role: str | None = None):
    """Return paginated users ordered by newest first."""
    query = User.query
    if role:
        query = query.filter_by(role=role)
    return query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def create_user(data: dict) -> User:
    """Create a new user (Admin action)."""
    email = sanitize_text(data["email"]).lower()
    if User.query.filter_by(email=email).first():
        raise UserServiceError("A user with that email already exists.", status_code=409)

    manager_id = data.get("manager_id")
    if manager_id is not None:
        manager = db.session.get(User, manager_id)
        if not manager or manager.role not in ("admin", "manager"):
            raise UserServiceError("Invalid manager_id specified.", status_code=422)

    user = User(
        name=sanitize_text(data["name"]),
        email=email,
        role=data["role"],
        manager_id=manager_id,
        is_active=data.get("is_active", True),
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.flush()

    record_audit(
        action="CREATE",
        entity_type="User",
        entity_id=user.id,
        after_data=user.to_dict(),
    )
    db.session.commit()
    return user


def update_user(user_id: int, data: dict) -> User:
    """Update user role, status, manager assignment, or unlock account."""
    user = db.session.get(User, user_id)
    if not user:
        raise UserServiceError("User not found.", status_code=404)

    before = user.to_dict()
    if "name" in data:
        user.name = sanitize_text(data["name"])
    if "role" in data:
        user.role = data["role"]
    if "manager_id" in data:
        manager_id = data["manager_id"]
        if manager_id == user.id:
            raise UserServiceError("A user cannot be their own manager.", status_code=422)
        if manager_id is not None:
            manager = db.session.get(User, manager_id)
            if not manager or manager.role not in ("admin", "manager"):
                raise UserServiceError("Invalid manager_id specified.", status_code=422)
        user.manager_id = manager_id
    if "is_active" in data:
        user.is_active = data["is_active"]
    if data.get("unlock"):
        user.failed_login_attempts = 0
        user.locked_until = None

    record_audit(
        action="UPDATE",
        entity_type="User",
        entity_id=user.id,
        before_data=before,
        after_data=user.to_dict(),
    )
    db.session.commit()
    return user


def update_profile(user: User, name: str) -> User:
    """Update the authenticated user's own profile."""
    before = user.to_dict()
    user.name = sanitize_text(name)
    record_audit(
        action="UPDATE",
        entity_type="User",
        entity_id=user.id,
        before_data=before,
        after_data=user.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    return user
