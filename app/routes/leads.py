"""Web routes for Lead Kanban board and creation."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from marshmallow import ValidationError

from app.models import LEAD_STAGES, User
from app.schemas.crm import LeadCreateSchema
from app.services.customer_service import list_customers
from app.services.exceptions import ServiceError
from app.services.lead_service import create_lead, list_leads
from app.utils.decorators import accessible_owner_ids

leads_bp = Blueprint("leads", __name__, url_prefix="/leads")


@leads_bp.get("")
@login_required
def board():
    """Render drag-and-drop Kanban pipeline board."""
    leads = list_leads(current_user, page=1, per_page=200).items
    columns = {stage: [] for stage in LEAD_STAGES}
    for lead in leads:
        columns.setdefault(lead.stage, []).append(lead)

    customers = list_customers(current_user, page=1, per_page=200).items
    ids = accessible_owner_ids(current_user)
    users_q = User.query.filter_by(is_active=True)
    if ids is not None:
        users_q = users_q.filter(User.id.in_(ids))
    owners = users_q.order_by(User.name).all()

    return render_template(
        "leads/board.html",
        stages=LEAD_STAGES,
        columns=columns,
        customers=customers,
        owners=owners,
    )


@leads_bp.post("/create")
@login_required
def create():
    """Create a lead from Kanban board form."""
    schema = LeadCreateSchema()
    raw_assignee = request.form.get("assigned_to")
    raw_val = request.form.get("estimated_value")
    try:
        payload = schema.load(
            {
                "title": request.form.get("title", ""),
                "customer_id": int(request.form.get("customer_id", 0)),
                "assigned_to": int(raw_assignee) if raw_assignee else current_user.id,
                "stage": request.form.get("stage", "New"),
                "source": request.form.get("source") or None,
                "estimated_value": float(raw_val) if raw_val else 0.0,
                "notes": request.form.get("notes") or None,
            }
        )
        create_lead(current_user, payload)
        flash("Lead added to pipeline.", "success")
    except (ValidationError, ValueError) as err:
        flash(str(err), "danger")
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("leads.board"))
