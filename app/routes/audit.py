"""Admin-only Audit Log web and API routes."""

from flask import Blueprint as FlaskBlueprint
from flask import render_template, request
from flask_login import login_required
from flask_smorest import Blueprint

from app.models.audit_log import AuditLog
from app.utils.decorators import admin_required
from app.utils.responses import api_success, pagination_meta

audit_bp = FlaskBlueprint("audit", __name__, url_prefix="/audit")

api_audit_blp = Blueprint(
    "api_audit",
    __name__,
    url_prefix="/api/v1/audit",
    description="Admin-only audit log endpoints",
)


def _query_audit_logs(page: int, per_page: int, entity_type: str | None, action: str | None):
    query = AuditLog.query
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if action:
        query = query.filter(AuditLog.action == action)
    return query.order_by(AuditLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


@audit_bp.get("")
@login_required
@admin_required
def index():
    """Render Admin-only Audit Log viewer."""
    page = max(1, request.args.get("page", 1, type=int))
    entity_type = request.args.get("entity_type") or None
    action = request.args.get("action") or None
    pagination = _query_audit_logs(page, 30, entity_type, action)
    return render_template(
        "audit/index.html",
        logs=pagination.items,
        pagination=pagination,
        entity_type=entity_type or "",
        action=action or "",
    )


@api_audit_blp.route("", methods=["GET"])
@login_required
@admin_required
def api_list_audit_logs():
    """Return paginated audit log entries (Admin-only)."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 30, type=int)))
    entity_type = request.args.get("entity_type") or None
    action = request.args.get("action") or None
    pagination = _query_audit_logs(page, per_page, entity_type, action)
    return api_success(
        data=[entry.to_dict() for entry in pagination.items],
        meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
    )
