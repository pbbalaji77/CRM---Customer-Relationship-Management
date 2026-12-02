"""Web routes for Customer management."""

from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from marshmallow import ValidationError

from app.models import User
from app.schemas.crm import CustomerCreateSchema, CustomerUpdateSchema
from app.services.activity_task_service import list_activities
from app.services.customer_service import (
    create_customer,
    export_customers_csv,
    get_customer_for_user,
    import_customers_csv,
    list_customers,
    soft_delete_customer,
    update_customer,
)
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids
from app.utils.security import validate_uploaded_file

customers_bp = Blueprint("customers", __name__, url_prefix="/customers")


def _visible_users():
    ids = accessible_owner_ids(current_user)
    q = User.query.filter_by(is_active=True)
    if ids is not None:
        q = q.filter(User.id.in_(ids))
    return q.order_by(User.name).all()


@customers_bp.get("")
@login_required
def index():
    """Customer list with search, filters, sorting, and pagination."""
    page = max(1, request.args.get("page", 1, type=int))
    q = request.args.get("q", "").strip() or None
    city = request.args.get("city", "").strip() or None
    company = request.args.get("company", "").strip() or None
    owner_id = request.args.get("owner_id", type=int)
    sort_by = request.args.get("sort_by", "created_at")
    sort_dir = request.args.get("sort_dir", "desc")

    try:
        pagination = list_customers(
            current_user,
            page=page,
            per_page=15,
            q=q,
            city=city,
            company=company,
            owner_id=owner_id,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
    except ServiceError as err:
        flash(err.message, "danger")
        return redirect(url_for("customers.index"))

    return render_template(
        "customers/index.html",
        customers=pagination.items,
        pagination=pagination,
        owners=_visible_users(),
        filters={
            "q": q or "",
            "city": city or "",
            "company": company or "",
            "owner_id": owner_id,
            "sort_by": sort_by,
            "sort_dir": sort_dir,
        },
    )


@customers_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    """Create a new customer."""
    if request.method == "POST":
        schema = CustomerCreateSchema()
        raw_owner = request.form.get("owner_id")
        try:
            payload = schema.load(
                {
                    "name": request.form.get("name", ""),
                    "email": request.form.get("email", ""),
                    "phone": request.form.get("phone") or None,
                    "company": request.form.get("company") or None,
                    "city": request.form.get("city") or None,
                    "address": request.form.get("address") or None,
                    "notes": request.form.get("notes") or None,
                    "owner_id": int(raw_owner) if raw_owner else current_user.id,
                }
            )
            customer = create_customer(current_user, payload)
            flash("Customer created.", "success")
            return redirect(url_for("customers.detail", customer_id=customer.id))
        except ValidationError as err:
            for msgs in err.messages.values():
                for msg in msgs:
                    flash(msg, "danger")
        except ServiceError as err:
            flash(err.message, "danger")

    return render_template(
        "customers/form.html", customer=None, owners=_visible_users()
    )


@customers_bp.get("/<int:customer_id>")
@login_required
def detail(customer_id: int):
    """Customer detail view with timeline, leads, deals, and tasks."""
    try:
        customer = get_customer_for_user(current_user, customer_id)
    except ServiceError as err:
        flash(err.message, "danger")
        return redirect(url_for("customers.index"))

    activities = list_activities(
        current_user, page=1, per_page=25, customer_id=customer.id
    ).items
    return render_template(
        "customers/detail.html",
        customer=customer,
        activities=activities,
        leads=customer.leads.all(),
        deals=customer.deals.all(),
        tasks=customer.tasks.all(),
    )


@customers_bp.route("/<int:customer_id>/edit", methods=["GET", "POST"])
@login_required
def edit(customer_id: int):
    """Edit an existing customer."""
    try:
        customer = get_customer_for_user(current_user, customer_id)
    except ServiceError as err:
        flash(err.message, "danger")
        return redirect(url_for("customers.index"))

    if request.method == "POST":
        schema = CustomerUpdateSchema()
        raw_owner = request.form.get("owner_id")
        try:
            payload = schema.load(
                {
                    "name": request.form.get("name", ""),
                    "email": request.form.get("email", ""),
                    "phone": request.form.get("phone") or None,
                    "company": request.form.get("company") or None,
                    "city": request.form.get("city") or None,
                    "address": request.form.get("address") or None,
                    "notes": request.form.get("notes") or None,
                    "owner_id": int(raw_owner) if raw_owner else customer.owner_id,
                }
            )
            update_customer(current_user, customer.id, payload)
            flash("Customer updated.", "success")
            return redirect(url_for("customers.detail", customer_id=customer.id))
        except ValidationError as err:
            for msgs in err.messages.values():
                for msg in msgs:
                    flash(msg, "danger")
        except ServiceError as err:
            flash(err.message, "danger")

    return render_template(
        "customers/form.html", customer=customer, owners=_visible_users()
    )


@customers_bp.post("/<int:customer_id>/delete")
@login_required
def delete(customer_id: int):
    """Soft-delete a customer from UI."""
    try:
        soft_delete_customer(current_user, customer_id)
        flash("Customer deleted.", "info")
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("customers.index"))


@customers_bp.get("/export")
@login_required
def export_csv():
    """Download CSV of visible customers."""
    csv_data = export_customers_csv(current_user)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=customers.csv"},
    )


@customers_bp.post("/import")
@login_required
def import_csv():
    """Import customers from uploaded CSV file."""
    file = request.files.get("file")
    if not file:
        flash("Please select a CSV file.", "danger")
        return redirect(url_for("customers.index"))
    ok, msg = validate_uploaded_file(file.filename, ("csv",))
    if not ok:
        flash(msg, "danger")
        return redirect(url_for("customers.index"))
    try:
        csv_text = file.read().decode("utf-8-sig")
        summary = import_customers_csv(current_user, csv_text)
        flash(
            f"Imported {summary['created']} customers ({summary['skipped']} skipped).",
            "success",
        )
    except (UnicodeDecodeError, ServiceError) as err:
        flash(getattr(err, "message", "Failed to parse CSV file."), "danger")
    return redirect(url_for("customers.index"))
