"""Marshmallow schemas for authentication and password workflows."""

from marshmallow import Schema, ValidationError, fields, validates, validates_schema

from app.utils.security import sanitize_text, validate_password_strength


class LoginSchema(Schema):
    """Schema for login credentials."""

    email = fields.Email(required=True)
    password = fields.Str(required=True, load_only=True)
    remember = fields.Bool(load_default=False)

    @validates("email")
    def clean_email(self, value: str, **kwargs) -> None:
        if not sanitize_text(value):
            raise ValidationError("Email is required.")


class ChangePasswordSchema(Schema):
    """Schema for authenticated password change."""

    current_password = fields.Str(required=True, load_only=True)
    new_password = fields.Str(required=True, load_only=True)
    confirm_password = fields.Str(required=True, load_only=True)

    @validates("new_password")
    def check_password_strength(self, value: str, **kwargs) -> None:
        ok, msg = validate_password_strength(value)
        if not ok:
            raise ValidationError(msg)

    @validates_schema
    def check_passwords_match(self, data: dict, **kwargs) -> None:
        if data.get("new_password") != data.get("confirm_password"):
            raise ValidationError(
                {"confirm_password": ["New password and confirmation do not match."]}
            )


class ForgotPasswordSchema(Schema):
    """Schema for initiating password reset email."""

    email = fields.Email(required=True)


class ResetPasswordSchema(Schema):
    """Schema for resetting password with a signed email token."""

    token = fields.Str(required=True)
    new_password = fields.Str(required=True, load_only=True)
    confirm_password = fields.Str(required=True, load_only=True)

    @validates("new_password")
    def check_password_strength(self, value: str, **kwargs) -> None:
        ok, msg = validate_password_strength(value)
        if not ok:
            raise ValidationError(msg)

    @validates_schema
    def check_passwords_match(self, data: dict, **kwargs) -> None:
        if data.get("new_password") != data.get("confirm_password"):
            raise ValidationError(
                {"confirm_password": ["Passwords do not match."]}
            )
