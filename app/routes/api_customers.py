"""REST API v1 Customer endpoints."""

from flask import Response, request
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.schemas.crm import CustomerCreateSchema, CustomerUpdateSchema
from app.services.customer_service import (
    create_customer,
    export_customers_csv,
    get_customer_for_user,
    import_customers_csv,
    list_customers,
    restore_customer,
    soft_delete_customer,
    update_customer,
)
from app.services.dsa_service import get_cached_customer_dict
from app.services.exceptions import ServiceError
from app.utils.responses import api_error, api_success, pagination_meta
from app.utils.security import validate_uploaded_file

api_customers_blp = Blueprint(
    "api_customers",
    __name__,
    url_prefix="/api/v1/customers",
    description="Customer management endpoints",
)


@api_customers_blp.route("", methods=["GET"])
@login_required
def api_list_customers():
    """List customers with search, filters, sorting, and pagination."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 20, type=int)))
    q = request.args.get("q") or None
    city = request.args.get("city") or None
    company = request.args.get("company") or None
    owner_id = request.args.get("owner_id", type=int)
    sort_by = request.args.get("sort_by", "created_at")
    sort_dir = request.args.get("sort_dir", "desc")

    try:
        pagination = list_customers(
            current_user,
            page=page,
            per_page=per_page,
            q=q,
            city=city,
            company=company,
            owner_id=owner_id,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
        return api_success(
            data=[c.to_dict() for c in pagination.items],
            meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
        )
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_customers_blp.route("", methods=["POST"])
@login_required
@api_customers_blp.arguments(CustomerCreateSchema)
def api_create_customer(payload):
    """Create a new customer with duplicate checking."""
    try:
        customer = create_customer(current_user, payload)
        return api_success(data=customer.to_dict(), status_code=201)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_customers_blp.route("/<int:customer_id>", methods=["GET"])
@login_required
def api_get_customer(customer_id: int):
    """Retrieve a single customer by ID (LRU-cached)."""
    try:
        cached = get_cached_customer_dict(current_user, customer_id)
        if cached is not None:
            return api_success(data=cached, meta={"cache_hit": True})
        customer = get_customer_for_user(current_user, customer_id)
        return api_success(data=customer.to_dict(), meta={"cache_hit": False})
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_customers_blp.route("/<int:customer_id>", methods=["PATCH"])
@login_required
@api_customers_blp.arguments(CustomerUpdateSchema)
def api_update_customer(payload, customer_id: int):
    """Update a customer record."""
    try:
        customer = update_customer(current_user, customer_id, payload)
        return api_success(data=customer.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_customers_blp.route("/<int:customer_id>", methods=["DELETE"])
@login_required
def api_delete_customer(customer_id: int):
    """Soft-delete a customer record."""
    try:
        customer = soft_delete_customer(current_user, customer_id)
        return api_success(data=customer.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_customers_blp.route("/<int:customer_id>/restore", methods=["POST"])
@login_required
def api_restore_customer(customer_id: int):
    """Restore a soft-deleted customer record."""
    try:
        customer = restore_customer(current_user, customer_id)
        return api_success(data=customer.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_customers_blp.route("/export", methods=["GET"])
@login_required
def api_export_customers():
    """Export accessible customers as CSV."""
    csv_data = export_customers_csv(current_user)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=customers.csv"},
    )


@api_customers_blp.route("/import", methods=["POST"])
@login_required
def api_import_customers():
    """Import customers from uploaded CSV file."""
    file = request.files.get("file")
    if not file:
        return api_error("No CSV file uploaded under 'file'.", status_code=400)
    ok, msg = validate_uploaded_file(file.filename, ("csv",))
    if not ok:
        return api_error(msg, status_code=422)
    try:
        csv_text = file.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        return api_error("File must be UTF-8 encoded CSV.", status_code=422)

    try:
        summary = import_customers_csv(current_user, csv_text)
        return api_success(data=summary)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
