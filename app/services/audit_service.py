"""Audit logging service for recording before/after entity snapshots."""

from typing import Any

from flask import has_request_context, request
from flask_login import current_user

from app.extensions import db
from app.models.audit_log import AuditLog


def record_audit(
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    user_id: int | None = None,
    commit: bool = False,
) -> AuditLog:
    """Create an AuditLog entry capturing actor, entity, and before/after state."""
    resolved_user_id = user_id
    ip_address = None

    if has_request_context():
        if resolved_user_id is None and current_user.is_authenticated:
            resolved_user_id = current_user.id
        ip_address = request.headers.get("X-Forwarded-For", request.remote_addr)
        if ip_address and "," in ip_address:
            ip_address = ip_address.split(",")[0].strip()

    entry = AuditLog(
        user_id=resolved_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_data=before_data,
        after_data=after_data,
        ip_address=ip_address,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry
