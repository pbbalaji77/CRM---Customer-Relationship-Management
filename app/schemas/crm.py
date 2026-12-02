"""Marshmallow validation schemas for Customers, Leads, Deals, Activities, and Tasks."""

from marshmallow import Schema, ValidationError, fields, validate, validates

from app.models import (
    ACTIVITY_TYPES,
    DEAL_STATUSES,
    LEAD_STAGES,
    TASK_PRIORITIES,
    TASK_STATUSES,
)
from app.utils.security import sanitize_text


class CustomerCreateSchema(Schema):
    """Schema for creating a customer record."""

    name = fields.Str(required=True, validate=validate.Length(min=2, max=150))
    email = fields.Email(required=True)
    phone = fields.Str(allow_none=True, load_default=None, validate=validate.Length(max=40))
    company = fields.Str(allow_none=True, load_default=None, validate=validate.Length(max=150))
    city = fields.Str(allow_none=True, load_default=None, validate=validate.Length(max=100))
    address = fields.Str(allow_none=True, load_default=None, validate=validate.Length(max=255))
    notes = fields.Str(allow_none=True, load_default=None)
    owner_id = fields.Int(allow_none=True, load_default=None)

    @validates("name")
    def clean_name(self, value: str, **kwargs) -> None:
        if not sanitize_text(value):
            raise ValidationError("Customer name cannot be blank.")


class CustomerUpdateSchema(Schema):
    """Schema for updating an existing customer."""

    name = fields.Str(validate=validate.Length(min=2, max=150))
    email = fields.Email()
    phone = fields.Str(allow_none=True, validate=validate.Length(max=40))
    company = fields.Str(allow_none=True, validate=validate.Length(max=150))
    city = fields.Str(allow_none=True, validate=validate.Length(max=100))
    address = fields.Str(allow_none=True, validate=validate.Length(max=255))
    notes = fields.Str(allow_none=True)
    owner_id = fields.Int(allow_none=True)


class LeadCreateSchema(Schema):
    """Schema for creating a sales lead."""

    title = fields.Str(required=True, validate=validate.Length(min=2, max=200))
    customer_id = fields.Int(required=True)
    assigned_to = fields.Int(allow_none=True, load_default=None)
    stage = fields.Str(load_default="New", validate=validate.OneOf(LEAD_STAGES))
    source = fields.Str(allow_none=True, load_default=None, validate=validate.Length(max=80))
    estimated_value = fields.Float(load_default=0.0, validate=validate.Range(min=0))
    notes = fields.Str(allow_none=True, load_default=None)


class LeadUpdateSchema(Schema):
    """Schema for updating a sales lead."""

    title = fields.Str(validate=validate.Length(min=2, max=200))
    assigned_to = fields.Int(allow_none=True)
    source = fields.Str(allow_none=True, validate=validate.Length(max=80))
    estimated_value = fields.Float(validate=validate.Range(min=0))
    notes = fields.Str(allow_none=True)


class LeadStageSchema(Schema):
    """Schema for transitioning a lead pipeline stage."""

    stage = fields.Str(required=True, validate=validate.OneOf(LEAD_STAGES))


class DealCreateSchema(Schema):
    """Schema for creating a deal."""

    title = fields.Str(required=True, validate=validate.Length(min=2, max=200))
    customer_id = fields.Int(required=True)
    lead_id = fields.Int(allow_none=True, load_default=None)
    owner_id = fields.Int(allow_none=True, load_default=None)
    value = fields.Float(required=True, validate=validate.Range(min=0))
    currency = fields.Str(load_default="USD", validate=validate.Length(min=3, max=10))
    expected_close_date = fields.Date(allow_none=True, load_default=None)
    probability = fields.Int(load_default=50, validate=validate.Range(min=0, max=100))
    status = fields.Str(load_default="Open", validate=validate.OneOf(DEAL_STATUSES))
    notes = fields.Str(allow_none=True, load_default=None)


class DealUpdateSchema(Schema):
    """Schema for updating a deal."""

    title = fields.Str(validate=validate.Length(min=2, max=200))
    owner_id = fields.Int(allow_none=True)
    value = fields.Float(validate=validate.Range(min=0))
    currency = fields.Str(validate=validate.Length(min=3, max=10))
    expected_close_date = fields.Date(allow_none=True)
    probability = fields.Int(validate=validate.Range(min=0, max=100))
    status = fields.Str(validate=validate.OneOf(DEAL_STATUSES))
    notes = fields.Str(allow_none=True)


class ActivityCreateSchema(Schema):
    """Schema for logging a customer activity."""

    customer_id = fields.Int(required=True)
    activity_type = fields.Str(required=True, validate=validate.OneOf(ACTIVITY_TYPES))
    subject = fields.Str(required=True, validate=validate.Length(min=2, max=200))
    description = fields.Str(allow_none=True, load_default=None)
    occurred_at = fields.DateTime(allow_none=True, load_default=None)


class TaskCreateSchema(Schema):
    """Schema for creating a task/reminder."""

    title = fields.Str(required=True, validate=validate.Length(min=2, max=200))
    description = fields.Str(allow_none=True, load_default=None)
    customer_id = fields.Int(allow_none=True, load_default=None)
    assigned_to = fields.Int(allow_none=True, load_default=None)
    due_date = fields.DateTime(required=True)
    priority = fields.Str(load_default="medium", validate=validate.OneOf(TASK_PRIORITIES))
    status = fields.Str(load_default="pending", validate=validate.OneOf(TASK_STATUSES))


class TaskUpdateSchema(Schema):
    """Schema for updating a task."""

    title = fields.Str(validate=validate.Length(min=2, max=200))
    description = fields.Str(allow_none=True)
    assigned_to = fields.Int()
    due_date = fields.DateTime()
    priority = fields.Str(validate=validate.OneOf(TASK_PRIORITIES))
    status = fields.Str(validate=validate.OneOf(TASK_STATUSES))
