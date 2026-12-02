"""REST API v1 Deal endpoints."""

from flask import request
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.schemas.crm import DealCreateSchema, DealUpdateSchema
from app.services.deal_service import (
    create_deal,
    delete_deal,
    get_deal_for_user,
    list_deals,
    update_deal,
)
from app.services.exceptions import ServiceError
from app.utils.responses import api_error, api_success, pagination_meta

api_deals_blp = Blueprint(
    "api_deals",
    __name__,
    url_prefix="/api/v1/deals",
    description="Commercial deal endpoints",
)


@api_deals_blp.route("", methods=["GET"])
@login_required
def api_list_deals():
    """List deals with pagination and filters."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 20, type=int)))
    status = request.args.get("status") or None
    owner_id = request.args.get("owner_id", type=int)

    try:
        pagination = list_deals(
            current_user, page=page, per_page=per_page, status=status, owner_id=owner_id
        )
        return api_success(
            data=[d.to_dict() for d in pagination.items],
            meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
        )
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_deals_blp.route("", methods=["POST"])
@login_required
@api_deals_blp.arguments(DealCreateSchema)
def api_create_deal(payload):
    """Create a deal."""
    try:
        deal = create_deal(current_user, payload)
        return api_success(data=deal.to_dict(), status_code=201)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_deals_blp.route("/<int:deal_id>", methods=["GET"])
@login_required
def api_get_deal(deal_id: int):
    """Retrieve a single deal."""
    try:
        deal = get_deal_for_user(current_user, deal_id)
        return api_success(data=deal.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_deals_blp.route("/<int:deal_id>", methods=["PATCH"])
@login_required
@api_deals_blp.arguments(DealUpdateSchema)
def api_update_deal(payload, deal_id: int):
    """Update deal details."""
    try:
        deal = update_deal(current_user, deal_id, payload)
        return api_success(data=deal.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_deals_blp.route("/<int:deal_id>", methods=["DELETE"])
@login_required
def api_delete_deal(deal_id: int):
    """Delete a deal."""
    try:
        delete_deal(current_user, deal_id)
        return api_success(data={"deleted": True, "id": deal_id})
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
