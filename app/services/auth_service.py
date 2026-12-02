"""Authentication, password reset, and lockout business logic."""

from flask import current_app, url_for
from flask_login import login_user, logout_user
from flask_mail import Message
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.extensions import db, mail
from app.models.user import User
from app.services.audit_service import record_audit


class AuthError(Exception):
    """Domain exception for authentication failures."""

    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _reset_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(
        secret_key=current_app.config["SECRET_KEY"],
        salt=current_app.config["SECURITY_PASSWORD_SALT"],
    )


def authenticate_user(email: str, password: str, remember: bool = False) -> User:
    """Authenticate a user with lockout enforcement and audit logging."""
    normalized_email = (email or "").strip().lower()
    user = User.query.filter_by(email=normalized_email).first()

    if user is None:
        raise AuthError("Invalid email or password.", status_code=401)

    if not user.is_active:
        raise AuthError("Account is disabled. Contact an administrator.", status_code=403)

    if user.is_locked():
        raise AuthError(
            "Account temporarily locked due to repeated failed login attempts. Try again later.",
            status_code=429,
        )

    if not user.check_password(password):
        max_attempts = current_app.config.get("MAX_FAILED_LOGINS", 5)
        lockout_minutes = current_app.config.get("LOCKOUT_MINUTES", 15)
        user.register_failed_login(
            max_attempts=max_attempts, lockout_minutes=lockout_minutes
        )
        db.session.commit()
        if user.is_locked():
            raise AuthError(
                "Too many failed login attempts. Account is temporarily locked.",
                status_code=429,
            )
        raise AuthError("Invalid email or password.", status_code=401)

    user.reset_failed_logins()
    login_user(user, remember=remember)
    record_audit(
        action="LOGIN",
        entity_type="User",
        entity_id=user.id,
        after_data={"email": user.email},
        user_id=user.id,
    )
    db.session.commit()
    return user


def logout_current_user(user: User | None) -> None:
    """Log out the current user and record an audit event."""
    if user and user.is_authenticated:
        record_audit(
            action="LOGOUT",
            entity_type="User",
            entity_id=user.id,
            user_id=user.id,
            commit=True,
        )
    logout_user()


def change_user_password(
    user: User, current_password: str, new_password: str
) -> None:
    """Verify current password and update to new bcrypt hash."""
    if not user.check_password(current_password):
        raise AuthError("Current password is incorrect.", status_code=400)
    user.set_password(new_password)
    record_audit(
        action="PASSWORD_CHANGE",
        entity_type="User",
        entity_id=user.id,
        user_id=user.id,
    )
    db.session.commit()


def generate_password_reset_token(user: User) -> str:
    """Generate a timed, signed password reset token for a user."""
    return _reset_serializer().dumps({"user_id": user.id, "email": user.email})


def verify_password_reset_token(token: str) -> User:
    """Validate reset token signature and expiration and return User."""
    max_age = current_app.config.get("PASSWORD_RESET_MAX_AGE", 3600)
    try:
        payload = _reset_serializer().loads(token, max_age=max_age)
    except SignatureExpired as exc:
        raise AuthError("Password reset link has expired.", status_code=400) from exc
    except BadSignature as exc:
        raise AuthError("Invalid password reset token.", status_code=400) from exc

    user = db.session.get(User, payload.get("user_id"))
    if not user or user.email != payload.get("email"):
        raise AuthError("Invalid password reset token.", status_code=400)
    return user


def request_password_reset(email: str) -> str | None:
    """Send password reset email if account exists. Returns token for testing/logging."""
    normalized = (email or "").strip().lower()
    user = User.query.filter_by(email=normalized).first()
    if not user or not user.is_active:
        return None

    token = generate_password_reset_token(user)
    reset_url = url_for("auth.reset_password", token=token, _external=True)

    msg = Message(
        subject="CRM Pro - Password Reset Request",
        recipients=[user.email],
        body=(
            f"Hello {user.name},\n\n"
            f"Use the link below to reset your CRM Pro password (valid for 1 hour):\n"
            f"{reset_url}\n\n"
            "If you did not request this, you can safely ignore this email."
        ),
    )
    try:
        mail.send(msg)
    except Exception as exc:
        current_app.logger.warning("Failed sending reset email: %s", exc)
    return token


def complete_password_reset(token: str, new_password: str) -> User:
    """Verify reset token, update password, and clear lockouts."""
    user = verify_password_reset_token(token)
    user.set_password(new_password)
    user.reset_failed_logins()
    record_audit(
        action="PASSWORD_RESET",
        entity_type="User",
        entity_id=user.id,
        user_id=user.id,
    )
    db.session.commit()
    return user
