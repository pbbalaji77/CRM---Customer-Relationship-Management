"""Web routes for Deal management."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from marshmallow import ValidationError

from app.models import DEAL_STATUSES, User
from app.schemas.crm import DealCreateSchema
from app.services.customer_service import list_customers
from app.services.deal_service import create_deal, list_deals, update_deal
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids

deals_bp = Blueprint("deals", __name__, url_prefix="/deals")


@deals_bp.get("")
@login_required
def index():
    """List deals with status filter and creation form."""
    page = max(1, request.args.get("page", 1, type=int))
    status = request.args.get("status") or None
    pagination = list_deals(current_user, page=page, per_page=20, status=status)
    customers = list_customers(current_user, page=1, per_page=200).items
    ids = accessible_owner_ids(current_user)
    users_q = User.query.filter_by(is_active=True)
    if ids is not None:
        users_q = users_q.filter(User.id.in_(ids))
    owners = users_q.order_by(User.name).all()

    return render_template(
        "deals/index.html",
        deals=pagination.items,
        pagination=pagination,
        statuses=DEAL_STATUSES,
        status_filter=status,
        customers=customers,
        owners=owners,
    )


@deals_bp.post("/create")
@login_required
def create():
    """Create a deal from UI."""
    schema = DealCreateSchema()
    raw_date = request.form.get("expected_close_date")
    raw_owner = request.form.get("owner_id")
    try:
        payload = schema.load(
            {
                "title": request.form.get("title", ""),
                "customer_id": int(request.form.get("customer_id", 0)),
                "owner_id": int(raw_owner) if raw_owner else current_user.id,
                "value": float(request.form.get("value", 0)),
                "currency": request.form.get("currency", "USD"),
                "expected_close_date": (
                    date.fromisoformat(raw_date).isoformat() if raw_date else None
                ),
                "probability": int(request.form.get("probability", 50)),
                "status": request.form.get("status", "Open"),
                "notes": request.form.get("notes") or None,
            }
        )
        create_deal(current_user, payload)
        flash("Deal created.", "success")
    except (ValidationError, ValueError) as err:
        flash(str(err), "danger")
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("deals.index"))


@deals_bp.post("/<int:deal_id>/status")
@login_required
def update_status(deal_id: int):
    """Quickly mark a deal Open, Won, or Lost."""
    new_status = request.form.get("status", "Open")
    try:
        update_deal(current_user, deal_id, {"status": new_status})
        flash(f"Deal marked as {new_status}.", "success")
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("deals.index"))
