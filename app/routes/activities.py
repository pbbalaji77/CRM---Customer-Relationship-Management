"""Web routes for Customer Activity Timeline."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from marshmallow import ValidationError

from app.models import ACTIVITY_TYPES
from app.schemas.crm import ActivityCreateSchema
from app.services.activity_task_service import create_activity, list_activities
from app.services.customer_service import list_customers
from app.services.exceptions import ServiceError

activities_bp = Blueprint("activities", __name__, url_prefix="/activities")


@activities_bp.get("")
@login_required
def index():
    """Activity timeline view across accessible customers."""
    page = max(1, request.args.get("page", 1, type=int))
    activity_type = request.args.get("activity_type") or None
    pagination = list_activities(
        current_user, page=page, per_page=25, activity_type=activity_type
    )
    customers = list_customers(current_user, page=1, per_page=200).items
    return render_template(
        "activities/index.html",
        activities=pagination.items,
        pagination=pagination,
        activity_types=ACTIVITY_TYPES,
        type_filter=activity_type,
        customers=customers,
    )


@activities_bp.post("/create")
@login_required
def create():
    """Log an activity and redirect back to timeline or customer detail."""
    schema = ActivityCreateSchema()
    next_url = request.form.get("next") or url_for("activities.index")
    try:
        payload = schema.load(
            {
                "customer_id": int(request.form.get("customer_id", 0)),
                "activity_type": request.form.get("activity_type", "note"),
                "subject": request.form.get("subject", ""),
                "description": request.form.get("description") or None,
            }
        )
        create_activity(current_user, payload)
        flash("Activity logged.", "success")
    except (ValidationError, ValueError) as err:
        flash(str(err), "danger")
    except ServiceError as err:
        flash(err.message, "danger")
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("activities.index"))
