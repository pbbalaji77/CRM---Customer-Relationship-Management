"""REST API v1 Lead pipeline endpoints."""

from flask import request
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.schemas.crm import LeadCreateSchema, LeadStageSchema, LeadUpdateSchema
from app.services.exceptions import ServiceError
from app.services.lead_service import (
    create_lead,
    delete_lead,
    get_lead_for_user,
    list_leads,
    transition_lead_stage,
    update_lead,
)
from app.utils.responses import api_error, api_success, pagination_meta

api_leads_blp = Blueprint(
    "api_leads",
    __name__,
    url_prefix="/api/v1/leads",
    description="Lead pipeline endpoints",
)


@api_leads_blp.route("", methods=["GET"])
@login_required
def api_list_leads():
    """List leads with pagination and optional stage/assignee filters."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))
    stage = request.args.get("stage") or None
    assigned_to = request.args.get("assigned_to", type=int)

    try:
        pagination = list_leads(
            current_user, page=page, per_page=per_page, stage=stage, assigned_to=assigned_to
        )
        return api_success(
            data=[lead.to_dict() for lead in pagination.items],
            meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
        )
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_leads_blp.route("", methods=["POST"])
@login_required
@api_leads_blp.arguments(LeadCreateSchema)
def api_create_lead(payload):
    """Create a new sales lead."""
    try:
        lead = create_lead(current_user, payload)
        return api_success(data=lead.to_dict(), status_code=201)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_leads_blp.route("/<int:lead_id>", methods=["GET"])
@login_required
def api_get_lead(lead_id: int):
    """Retrieve a single lead."""
    try:
        lead = get_lead_for_user(current_user, lead_id)
        return api_success(data=lead.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_leads_blp.route("/<int:lead_id>", methods=["PATCH"])
@login_required
@api_leads_blp.arguments(LeadUpdateSchema)
def api_update_lead(payload, lead_id: int):
    """Update lead details."""
    try:
        lead = update_lead(current_user, lead_id, payload)
        return api_success(data=lead.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_leads_blp.route("/<int:lead_id>/stage", methods=["PATCH"])
@login_required
@api_leads_blp.arguments(LeadStageSchema)
def api_transition_lead_stage(payload, lead_id: int):
    """Transition lead stage using the pipeline state machine."""
    try:
        lead, previous_stage = transition_lead_stage(
            current_user, lead_id, payload["stage"]
        )
        return api_success(
            data={**lead.to_dict(), "previous_stage": previous_stage}
        )
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_leads_blp.route("/<int:lead_id>", methods=["DELETE"])
@login_required
def api_delete_lead(lead_id: int):
    """Delete a lead record."""
    try:
        delete_lead(current_user, lead_id)
        return api_success(data={"deleted": True, "id": lead_id})
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
