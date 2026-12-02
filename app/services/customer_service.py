"""Customer management business logic: CRUD, soft delete, search, CSV import/export."""

import csv
import io
import re

from sqlalchemy import asc, desc, or_

from app.dsa.hash_set import HashSet
from app.extensions import db
from app.models.base import utcnow
from app.models.customer import Customer
from app.models.user import User
from app.services.audit_service import record_audit
from app.services.dsa_service import (
    cache_customer_dict,
    invalidate_customer_cache,
    push_undo,
    sync_trie_remove,
    sync_trie_upsert,
)
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids, can_access_owner_id
from app.utils.security import sanitize_text

SORT_COLUMNS = {
    "name": Customer.name,
    "company": Customer.company,
    "city": Customer.city,
    "created_at": Customer.created_at,
}


def normalize_phone(phone: str | None) -> str:
    """Strip non-digit characters for consistent duplicate phone detection."""
    if not phone:
        return ""
    return re.sub(r"\D", "", phone)


def _build_customer_duplicate_sets(exclude_id: int | None = None) -> tuple[HashSet, HashSet]:
    """Build HashSets of active customer emails and normalized phones for O(1) lookup."""
    query = Customer.query.filter_by(is_deleted=False)
    if exclude_id is not None:
        query = query.filter(Customer.id != exclude_id)

    emails = HashSet()
    phones = HashSet()
    for row in query.with_entities(Customer.email, Customer.phone).all():
        if row.email:
            emails.add(row.email.lower())
        norm_p = normalize_phone(row.phone)
        if norm_p:
            phones.add(norm_p)
    return emails, phones


def _check_duplicate_customer(
    email: str,
    phone: str | None,
    exclude_id: int | None = None,
    email_set: HashSet | None = None,
    phone_set: HashSet | None = None,
) -> None:
    """Ensure no active customer shares the same email or normalized phone using HashSet."""
    if email_set is None or phone_set is None:
        email_set, phone_set = _build_customer_duplicate_sets(exclude_id=exclude_id)

    if email.lower() in email_set:
        raise ServiceError(
            f"A customer with email '{email}' already exists.", status_code=409
        )

    norm_phone = normalize_phone(phone)
    if norm_phone and norm_phone in phone_set:
        raise ServiceError(
            f"A customer with phone '{phone}' already exists.", status_code=409
        )


def list_customers(
    user: User,
    page: int = 1,
    per_page: int = 20,
    q: str | None = None,
    city: str | None = None,
    company: str | None = None,
    owner_id: int | None = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    include_deleted: bool = False,
):
    """Return paginated, filtered, sorted customers scoped to user's role."""
    query = Customer.query
    if not include_deleted:
        query = query.filter(Customer.is_deleted.is_(False))

    visible_owners = accessible_owner_ids(user)
    if visible_owners is not None:
        query = query.filter(Customer.owner_id.in_(visible_owners))

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Customer.name.ilike(term),
                Customer.email.ilike(term),
                Customer.phone.ilike(term),
                Customer.company.ilike(term),
            )
        )
    if city:
        query = query.filter(Customer.city.ilike(f"%{city.strip()}%"))
    if company:
        query = query.filter(Customer.company.ilike(f"%{company.strip()}%"))
    if owner_id is not None:
        if visible_owners is not None and owner_id not in visible_owners:
            raise ServiceError("Forbidden owner filter.", status_code=403)
        query = query.filter(Customer.owner_id == owner_id)

    sort_col = SORT_COLUMNS.get(sort_by, Customer.created_at)
    order_expr = asc(sort_col) if sort_dir == "asc" else desc(sort_col)
    return query.order_by(order_expr).paginate(
        page=page, per_page=per_page, error_out=False
    )


def get_customer_for_user(user: User, customer_id: int) -> Customer:
    """Fetch active customer, enforce RBAC, and record view in LRU cache."""
    customer = Customer.query.filter_by(id=customer_id, is_deleted=False).first()
    if not customer:
        raise ServiceError("Customer not found.", status_code=404)
    if not can_access_owner_id(user, customer.owner_id):
        raise ServiceError("You do not have access to this customer.", status_code=403)
    cache_customer_dict(customer.to_dict())
    return customer


def create_customer(user: User, data: dict) -> Customer:
    """Create a new customer after duplicate detection and RBAC validation."""
    email = sanitize_text(data["email"]).lower()
    phone = sanitize_text(data.get("phone"))
    _check_duplicate_customer(email, phone)

    owner_id = data.get("owner_id") or user.id
    if user.is_executive and owner_id != user.id:
        raise ServiceError("Executives can only assign customers to themselves.", status_code=403)
    if user.is_manager and owner_id not in set(user.get_team_user_ids()):
        raise ServiceError("Managers can only assign customers within their team.", status_code=403)

    customer = Customer(
        name=sanitize_text(data["name"]),
        email=email,
        phone=phone,
        company=sanitize_text(data.get("company")),
        city=sanitize_text(data.get("city")),
        address=sanitize_text(data.get("address")),
        notes=sanitize_text(data.get("notes")),
        owner_id=owner_id,
    )
    db.session.add(customer)
    db.session.flush()
    record_audit(
        action="CREATE",
        entity_type="Customer",
        entity_id=customer.id,
        after_data=customer.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    sync_trie_upsert(customer)
    return customer


def update_customer(user: User, customer_id: int, data: dict) -> Customer:
    """Update a customer record with duplicate and RBAC checks."""
    customer = get_customer_for_user(user, customer_id)
    before = customer.to_dict()

    new_email = sanitize_text(data["email"]).lower() if "email" in data else customer.email
    new_phone = sanitize_text(data["phone"]) if "phone" in data else customer.phone
    _check_duplicate_customer(new_email, new_phone, exclude_id=customer.id)

    if "name" in data:
        customer.name = sanitize_text(data["name"])
    customer.email = new_email
    customer.phone = new_phone
    for field in ("company", "city", "address", "notes"):
        if field in data:
            setattr(customer, field, sanitize_text(data[field]))
    if "owner_id" in data and data["owner_id"] is not None:
        if user.is_executive and data["owner_id"] != user.id:
            raise ServiceError("Executives cannot reassign customer ownership.", status_code=403)
        if user.is_manager and data["owner_id"] not in set(user.get_team_user_ids()):
            raise ServiceError("Managers cannot assign outside their team.", status_code=403)
        customer.owner_id = data["owner_id"]

    record_audit(
        action="UPDATE",
        entity_type="Customer",
        entity_id=customer.id,
        before_data=before,
        after_data=customer.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    invalidate_customer_cache(customer.id)
    sync_trie_upsert(customer)
    return customer


def soft_delete_customer(user: User, customer_id: int) -> Customer:
    """Soft delete a customer, update Trie/LRU cache, and push onto UndoStack."""
    customer = get_customer_for_user(user, customer_id)
    before = customer.to_dict()
    customer.soft_delete()
    record_audit(
        action="DELETE",
        entity_type="Customer",
        entity_id=customer.id,
        before_data=before,
        after_data=customer.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    invalidate_customer_cache(customer.id)
    sync_trie_remove(customer.id)
    push_undo(
        user.id,
        action_type="customer_delete",
        entity_id=customer.id,
        previous_state={"is_deleted": False},
    )
    return customer


def restore_customer(user: User, customer_id: int) -> Customer:
    """Restore a soft-deleted customer and re-index in Trie."""
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise ServiceError("Customer not found.", status_code=404)
    if not can_access_owner_id(user, customer.owner_id):
        raise ServiceError("Forbidden.", status_code=403)
    if not customer.is_deleted:
        return customer

    before = customer.to_dict()
    customer.is_deleted = False
    customer.deleted_at = None
    customer.updated_at = utcnow()
    record_audit(
        action="RESTORE",
        entity_type="Customer",
        entity_id=customer.id,
        before_data=before,
        after_data=customer.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    sync_trie_upsert(customer)
    return customer


def import_customers_csv(user: User, csv_text: str) -> dict[str, int | list[str]]:
    """Parse and import customer rows from CSV text, skipping duplicates."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames or "name" not in reader.fieldnames or "email" not in reader.fieldnames:
        raise ServiceError("CSV must contain 'name' and 'email' headers.", status_code=422)

    created = 0
    skipped = 0
    errors: list[str] = []

    for row_num, row in enumerate(reader, start=2):
        name = sanitize_text(row.get("name"))
        email = sanitize_text(row.get("email"))
        if not name or not email:
            errors.append(f"Row {row_num}: missing name or email.")
            skipped += 1
            continue
        try:
            create_customer(
                user,
                {
                    "name": name,
                    "email": email,
                    "phone": row.get("phone"),
                    "company": row.get("company"),
                    "city": row.get("city"),
                    "address": row.get("address"),
                    "notes": row.get("notes"),
                },
            )
            created += 1
        except ServiceError as err:
            errors.append(f"Row {row_num}: {err.message}")
            skipped += 1

    return {"created": created, "skipped": skipped, "errors": errors}


def export_customers_csv(user: User) -> str:
    """Export visible active customers as CSV string."""
    pagination = list_customers(user, page=1, per_page=10000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "name", "email", "phone", "company", "city", "address", "owner"])
    for c in pagination.items:
        writer.writerow(
            [
                c.id,
                c.name,
                c.email,
                c.phone or "",
                c.company or "",
                c.city or "",
                c.address or "",
                c.owner.name if c.owner else "",
            ]
        )
    return output.getvalue()
