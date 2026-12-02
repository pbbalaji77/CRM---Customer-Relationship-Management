"""Deal management business logic."""

from app.extensions import db
from app.models.base import utcnow
from app.models.customer import Customer
from app.models.deal import Deal
from app.models.user import User
from app.services.audit_service import record_audit
from app.services.exceptions import ServiceError
from app.services.notification_service import notify_user
from app.utils.decorators import accessible_owner_ids, can_access_owner_id
from app.utils.security import sanitize_text


def list_deals(
    user: User,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
    owner_id: int | None = None,
):
    """Return paginated deals visible to the current user."""
    query = Deal.query.join(Customer).filter(Customer.is_deleted.is_(False))
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Deal.owner_id.in_(visible))
    if status:
        query = query.filter(Deal.status == status)
    if owner_id is not None:
        if visible is not None and owner_id not in visible:
            raise ServiceError("Forbidden owner filter.", status_code=403)
        query = query.filter(Deal.owner_id == owner_id)
    return query.order_by(Deal.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def get_deal_for_user(user: User, deal_id: int) -> Deal:
    """Fetch a deal and enforce RBAC."""
    deal = db.session.get(Deal, deal_id)
    if not deal or (deal.customer and deal.customer.is_deleted):
        raise ServiceError("Deal not found.", status_code=404)
    if not can_access_owner_id(user, deal.owner_id):
        raise ServiceError("You do not have access to this deal.", status_code=403)
    return deal


def create_deal(user: User, data: dict) -> Deal:
    """Create a commercial deal linked to an active customer."""
    customer = Customer.query.filter_by(
        id=data["customer_id"], is_deleted=False
    ).first()
    if not customer:
        raise ServiceError("Customer not found.", status_code=404)
    if not can_access_owner_id(user, customer.owner_id):
        raise ServiceError("Forbidden customer reference.", status_code=403)

    owner_id = data.get("owner_id") or user.id
    if user.is_executive and owner_id != user.id:
        raise ServiceError("Executives can only own their own deals.", status_code=403)
    if user.is_manager and owner_id not in set(user.get_team_user_ids()):
        raise ServiceError("Managers cannot assign deals outside their team.", status_code=403)

    status = data.get("status", "Open")
    closed_at = utcnow() if status in ("Won", "Lost") else None

    deal = Deal(
        title=sanitize_text(data["title"]),
        customer_id=customer.id,
        lead_id=data.get("lead_id"),
        owner_id=owner_id,
        value=data["value"],
        currency=(data.get("currency") or "USD").upper(),
        expected_close_date=data.get("expected_close_date"),
        probability=data.get("probability", 50),
        status=status,
        closed_at=closed_at,
        notes=sanitize_text(data.get("notes")),
    )
    db.session.add(deal)
    db.session.flush()
    record_audit(
        action="CREATE",
        entity_type="Deal",
        entity_id=deal.id,
        after_data=deal.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    if deal.status == "Won" and deal.owner_id:
        notify_user(
            user_id=deal.owner_id,
            title="Deal Won!",
            message=f"Deal '{deal.title}' ({deal.currency} {float(deal.value):.2f}) is Won!",
            category="deal_won",
            link="/deals",
        )
    return deal


def update_deal(user: User, deal_id: int, data: dict) -> Deal:
    """Update deal attributes and closed_at timestamp when status changes."""
    deal = get_deal_for_user(user, deal_id)
    before = deal.to_dict()

    if "title" in data:
        deal.title = sanitize_text(data["title"])
    if "value" in data:
        deal.value = data["value"]
    if "currency" in data:
        deal.currency = data["currency"].upper()
    if "expected_close_date" in data:
        deal.expected_close_date = data["expected_close_date"]
    if "probability" in data:
        deal.probability = data["probability"]
    if "notes" in data:
        deal.notes = sanitize_text(data["notes"])
    if "owner_id" in data and data["owner_id"] is not None:
        if user.is_executive and data["owner_id"] != user.id:
            raise ServiceError("Executives cannot reassign deals.", status_code=403)
        if user.is_manager and data["owner_id"] not in set(user.get_team_user_ids()):
            raise ServiceError("Managers cannot assign outside their team.", status_code=403)
        deal.owner_id = data["owner_id"]
    prev_status = deal.status
    if "status" in data:
        new_status = data["status"]
        deal.status = new_status
        if new_status in ("Won", "Lost"):
            deal.closed_at = deal.closed_at or utcnow()
            if new_status == "Won":
                deal.probability = 100
        else:
            deal.closed_at = None

    record_audit(
        action="UPDATE",
        entity_type="Deal",
        entity_id=deal.id,
        before_data=before,
        after_data=deal.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    if prev_status != "Won" and deal.status == "Won" and deal.owner_id:
        notify_user(
            user_id=deal.owner_id,
            title="Deal Won!",
            message=f"Deal '{deal.title}' ({deal.currency} {float(deal.value):.2f}) is Won!",
            category="deal_won",
            link="/deals",
        )
    return deal


def delete_deal(user: User, deal_id: int) -> None:
    """Delete a deal record."""
    deal = get_deal_for_user(user, deal_id)
    before = deal.to_dict()
    record_audit(
        action="DELETE",
        entity_type="Deal",
        entity_id=deal.id,
        before_data=before,
        user_id=user.id,
    )
    db.session.delete(deal)
    db.session.commit()
