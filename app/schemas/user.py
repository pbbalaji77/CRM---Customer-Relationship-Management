"""Marshmallow schemas for user management (Admin CRUD & profile)."""

from marshmallow import Schema, ValidationError, fields, validate, validates

from app.models.user import USER_ROLES
from app.utils.security import validate_password_strength


class UserCreateSchema(Schema):
    """Schema for Admin creating a new user account."""

    name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    email = fields.Email(required=True)
    password = fields.Str(required=True, load_only=True)
    role = fields.Str(
        required=True, validate=validate.OneOf(USER_ROLES)
    )
    manager_id = fields.Int(allow_none=True, load_default=None)
    is_active = fields.Bool(load_default=True)

    @validates("password")
    def check_password(self, value: str, **kwargs) -> None:
        ok, msg = validate_password_strength(value)
        if not ok:
            raise ValidationError(msg)


class UserUpdateSchema(Schema):
    """Schema for updating an existing user account."""

    name = fields.Str(validate=validate.Length(min=2, max=120))
    role = fields.Str(validate=validate.OneOf(USER_ROLES))
    manager_id = fields.Int(allow_none=True)
    is_active = fields.Bool()
    unlock = fields.Bool(load_default=False)


class ProfileUpdateSchema(Schema):
    """Schema for self-service profile updates."""

    name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
