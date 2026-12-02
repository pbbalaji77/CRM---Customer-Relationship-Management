"""User model with role-based access control and bcrypt password hashing."""

from datetime import timedelta

import bcrypt
from flask import current_app
from flask_login import UserMixin

from app.extensions import db
from app.models.base import TimestampMixin, ensure_utc, utcnow

USER_ROLES = ("admin", "manager", "executive")


class User(UserMixin, TimestampMixin, db.Model):
    """Application user supporting Admin, Manager, and Executive roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="executive", index=True)
    manager_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime(timezone=True), nullable=True)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    # Self-referential relationship for Manager -> Executive teams
    team_members = db.relationship(
        "User",
        backref=db.backref("manager", remote_side=[id]),
        lazy="select",
    )

    customers = db.relationship(
        "Customer",
        back_populates="owner",
        lazy="dynamic",
        foreign_keys="Customer.owner_id",
    )
    leads = db.relationship(
        "Lead",
        back_populates="assignee",
        lazy="dynamic",
        foreign_keys="Lead.assigned_to",
    )
    deals = db.relationship(
        "Deal",
        back_populates="owner",
        lazy="dynamic",
        foreign_keys="Deal.owner_id",
    )
    activities = db.relationship(
        "Activity",
        back_populates="user",
        lazy="dynamic",
        foreign_keys="Activity.user_id",
    )
    assigned_tasks = db.relationship(
        "Task",
        back_populates="assignee",
        lazy="dynamic",
        foreign_keys="Task.assigned_to",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store password using bcrypt."""
        rounds = current_app.config.get("BCRYPT_LOG_ROUNDS", 12) if current_app else 12
        salt = bcrypt.gensalt(rounds=rounds)
        self.password_hash = bcrypt.hashpw(
            raw_password.encode("utf-8"), salt
        ).decode("utf-8")

    def check_password(self, raw_password: str) -> bool:
        """Verify plaintext password against stored bcrypt hash."""
        if not self.password_hash:
            return False
        return bcrypt.checkpw(
            raw_password.encode("utf-8"), self.password_hash.encode("utf-8")
        )

    def is_locked(self) -> bool:
        """Return True if the account is currently locked out."""
        if self.locked_until is None:
            return False
        return ensure_utc(self.locked_until) > utcnow()

    def register_failed_login(
        self, max_attempts: int = 5, lockout_minutes: int = 15
    ) -> None:
        """Increment failed login attempts and lock account if threshold exceeded."""
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= max_attempts:
            self.locked_until = utcnow() + timedelta(minutes=lockout_minutes)

    def reset_failed_logins(self) -> None:
        """Reset failed login counter and update last login timestamp."""
        self.failed_login_attempts = 0
        self.locked_until = None
        self.last_login_at = utcnow()

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_manager(self) -> bool:
        return self.role == "manager"

    @property
    def is_executive(self) -> bool:
        return self.role == "executive"

    def get_team_user_ids(self) -> list[int]:
        """Return user IDs accessible to this user based on role."""
        if self.is_admin:
            return [u.id for u in User.query.with_entities(User.id).all()]
        if self.is_manager:
            ids = [self.id] + [member.id for member in self.team_members]
            return ids
        return [self.id]

    def to_dict(self) -> dict:
        """Serialize user without sensitive credentials."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "manager_id": self.manager_id,
            "is_active": self.is_active,
            "is_locked": self.is_locked(),
            "last_login_at": (
                ensure_utc(self.last_login_at).isoformat()
                if self.last_login_at
                else None
            ),
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
            "updated_at": (
                ensure_utc(self.updated_at).isoformat() if self.updated_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email} ({self.role})>"
